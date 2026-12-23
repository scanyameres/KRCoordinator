"""Working on cases: start one, answer a review, add a reply, watch a run.

This is the layer between the graph and whoever uses it (the API in
`app/api.py`, the terminal demo in `app/run_case.py`).

A case is identified by the id of its first email, which is also the graph's
thread_id. Everything about a case is read from the state the graph saved.
A later email can be linked to an existing case (`attach_email`): it is then
shown with that case and runs on its thread. The links are kept in a small
JSON file, `EMAIL_LINKS`.

Runs happen in the background: `launch` starts the graph in its own thread
and returns at once, and `case_view` can be asked at any moment what the case
looks like and which nodes are running. That is how the interface shows the
graph working, step by step.
"""

import json
import threading
from datetime import date, datetime
from functools import lru_cache

from langchain_core.messages import HumanMessage
from langgraph.types import Command

from app import calendar_store, usage
from app.calendar_store import events_of_case, forget_case_events
from app.config import EMAIL_LINKS
from app.emails import forget_sent_emails, load_emails, mark_read, was_sent
from app.planning.graph import CHECKS, DRAFTERS, build_graph
from app.planning.knowledge import calendar_change_preview
from app.planning.nodes import (
    accepted,
    all_conflicts,
    equipment_with,
    calendar_plan,
    cancelling,
    in_planning,
    is_series,
    on_event_path,
    rejected_dates,
    rejected_details,
    staff_reasons,
)
from app.planning.state import (
    past_dates_in,
    DETAIL_NAMES,
    MANDATORY_DETAILS,
    EventDetails,
    all_sessions,
    detail_status,
)
from app.settings import get


# The statuses in which a run has ended and the next email can come in.
ANSWERED = ("reply_sent", "event_confirmed", "event_cancelled", "handled_manually")
# Statuses of a case whose event is still being planned: its dates are held
# as tentative (orange), and staff may still have to decide something.
PLANNING = ("running", "error", "waiting_for_review", "reply_sent")


class CaseError(Exception):
    """An action that does not fit the current status of the case."""


# The details that hold yes/no; every other detail is a short text.
YES_NO_DETAILS = [name for name in DETAIL_NAMES if EventDetails.model_fields[name].annotation is bool]


def detail_problem(name: str, value) -> str | None:
    """Why a value cannot be used for a detail, or None if it is fine.

    The date and the times must have the form the calendar needs (YYYY-MM-DD
    and HH:MM), so a typo cannot stop the event from being entered later.
    The date must not be in the past: an event is always still to come.
    """
    if name in YES_NO_DETAILS:
        return None if isinstance(value, bool) else "must be yes or no"
    if not isinstance(value, str) or len(value) > 200:
        return "must be a short text"
    try:
        if name == "date":
            date.fromisoformat(value)
            if len(value) != 10:
                raise ValueError
        elif name in ("start_time", "end_time"):
            datetime.strptime(value, "%H:%M")
    except ValueError:
        return "must look like 2027-01-30" if name == "date" else "must look like 14:00"
    if name == "date" and date.fromisoformat(value) < date.today():
        return "is in the past"
    return None


def calendar_missing(case_id: str, state: dict) -> list[str]:
    """What is missing in the calendar for a confirmed event, in words:
    dates that could not be added, and entries made at the confirmation
    that are no longer there (read back from the calendar itself, by id).

    Empty for an event not confirmed yet. The interface shows a confirmation
    sign only when this is empty: every date arrived (in Google Calendar).
    Entries moved later keep their id, so a moved date is not "missing".
    """
    if not state.get("calendar_event"):
        return []
    there = {e["id"] for e in events_of_case(case_id)}
    gone = [
        f"{e['date']} {e['start']}-{e['end']} (no longer in the calendar)"
        for e in state.get("calendar_events") or [state["calendar_event"]]
        if e["id"] not in there
    ]
    return [f"{failed} (could not be added)" for failed in state.get("calendar_failed") or []] + gone


def acceptable(state: dict) -> list[str]:
    """The doubts a volunteer can "Accept" right now, as keys (see
    `accepted` in nodes.py): every point under "Staff to decide", every
    check that is not plainly ok, and every detail in discussion or ruled out.
    Not the past-emails check: it informs the draft but decides nothing, so
    there is nothing to accept.
    """
    if not in_planning(state) or not state.get("event"):
        return []
    keys = [item["key"] for item in staff_reasons(state)]
    for name in ("values_check", "calendar_check", "infrastructure_check"):
        check = state.get(name) or {}
        unsure = check.get("status", "ok") != "ok" or check.get("confidence", 1) < get("confidence_threshold")
        if check and not check.get("skipped") and unsure and not accepted(state, f"check:{name}"):
            keys.append(f"check:{name}")
    rejected = rejected_details(state)
    for name in DETAIL_NAMES:
        if detail_status(state["event"], name, rejected) in ("in_discussion", "rejected"):
            keys.append(f"detail:{name}")
    return list(dict.fromkeys(keys))


def taken_dates(state: dict) -> list[str]:
    """The dates of the event the calendar check found taken (and staff
    have not accepted yet), e.g. ["2027-01-20"]. Empty if none."""
    if not in_planning(state):
        return []
    taken = set(rejected_dates(state))
    sessions = all_sessions(state.get("event"))
    if sessions and set(rejected_details(state)) & {"date", "start_time", "end_time"}:
        taken.add(sessions[0]["date"])  # the first date, or its time, is taken
    return sorted(d for d in taken if d)


def risky_accepts(state: dict) -> list[str]:
    """The keys whose acceptance would let a taken date through: the date or
    a time the calendar check ruled out, and the calendar check itself while
    it reports a clash. They can double-book the room, so the interface
    shows them in red and asks again, and `check_review_answer` refuses
    them without that second yes (`confirm_risk`)."""
    if not taken_dates(state):
        return []
    keys = [f"detail:{name}" for name in ("date", "start_time", "end_time")]
    return [*keys, "check:calendar_check"]


def check_review_answer(state: dict, answer: dict) -> dict:
    """Check a "details" answer ("Save details") before the graph sees it.

    Returns the answer, with the detail values cleaned (trimmed) and only
    the fields the graph needs. Raises CaseError with a message for the
    volunteer. Other answers are passed on as they are.
    """
    if answer["action"] != "details":
        return answer
    if not in_planning(state):
        raise CaseError("This works only for an event request, or a change of an event, that is not confirmed yet.")
    accept = list(dict.fromkeys(answer.get("accept") or []))
    if any(key not in acceptable(state) for key in accept):
        raise CaseError("A point cannot be accepted (any more). Please reload the case.")
    if set(accept) & set(risky_accepts(state)) and not answer.get("confirm_risk"):
        raise CaseError("This date is taken in the calendar. Please confirm the warning first.")
    details = {}
    for name, value in (answer.get("details") or {}).items():
        if name not in DETAIL_NAMES:
            raise CaseError(f"There is no event detail called '{name}'.")
        value = value.strip() if isinstance(value, str) else value
        if value not in (None, "") and (problem := detail_problem(name, value)):
            raise CaseError(f"{name} {problem}.")
        details[name] = value
    if not details and not accept:
        raise CaseError("Nothing was changed or accepted.")
    return {"action": "details", "details": details, "accept": accept}


@lru_cache  # build the graph (and open the case database) once
def get_graph():
    return build_graph()


def config_for(case_id: str) -> dict:
    """Every run on the graph must say which thread (case) it belongs to."""
    return {"configurable": {"thread_id": case_id}}


# ---------------------------------------------------------------------------
# Emails that belong to an existing case
# ---------------------------------------------------------------------------
def _load_links() -> dict[str, str]:
    """Which email belongs to which case: {email_id: case_id}."""
    if not EMAIL_LINKS.exists():
        return {}
    return json.loads(EMAIL_LINKS.read_text(encoding="utf-8"))


def _save_links(links: dict[str, str]) -> None:
    EMAIL_LINKS.parent.mkdir(exist_ok=True)
    EMAIL_LINKS.write_text(json.dumps(links, indent=2), encoding="utf-8")


def case_for_email(email_id: str) -> str:
    """The case an email belongs to: a linked case, or the email's own case."""
    return _load_links().get(email_id, email_id)


def email_text(email: dict) -> str:
    """An email as the graph receives it: sender and subject, then the text."""
    return f"From: {email['sender']}\nSubject: {email['subject']}\n\n{email['body']}"


# ---------------------------------------------------------------------------
# Progress of runs
# ---------------------------------------------------------------------------
# What the background runs are doing right now, per case. This is kept in
# memory only: it describes the current run, not the case, and is gone after a
# restart. The lock is needed because the run threads write to it while the
# API reads from it.
_progress: dict[str, dict] = {}
_lock = threading.Lock()


def launch(case_id: str, graph_input, new_email: bool) -> None:
    """Start a graph run for a case in a background thread.

    `new_email=True` clears the list of finished nodes, because the graph
    starts from the top. A review answer continues the same run, so the
    finished nodes stay.

    Refused when today's cost limit is reached (`app/usage.py`). A run that
    reaches the limit half-way is stopped by the model's usage tracker
    instead, and ends as an error on the case (see `_work`).
    """
    if usage.limit_reached():
        raise CaseError(usage.limit_message())
    with _lock:
        previous = _progress.get(case_id)
        if previous and previous["active"]:
            raise CaseError("The assistant is still working on this case.")
        keep = not new_email and previous is not None
        _progress[case_id] = {
            "active": True,
            "running": [],  # nodes working right now
            "done": previous["done"] if keep else [],  # nodes finished in this run
            "tools_used": previous["tools_used"] if keep else [],
            # False while a new email is not sorted yet: until then the saved
            # state still describes the round before (see `case_view`).
            "triaged": not new_email,
            "error": None,
        }
    threading.Thread(target=_work, args=(case_id, graph_input), daemon=True).start()


def _work(case_id: str, graph_input) -> None:
    """Run the graph and note every node that starts or finishes."""
    progress = _progress[case_id]
    try:
        # "tasks" reports each node when it starts and when it finishes;
        # "custom" carries the messages sent by `report_tool_use`.
        # subgraphs=True also passes on what happens inside the calendar
        # agent, which is a small graph of its own. `inside` says where an
        # event comes from: empty for our graph, filled for the agent.
        stream = get_graph().stream(
            graph_input,
            config_for(case_id),
            stream_mode=["tasks", "custom"],
            subgraphs=True,
        )
        for inside, mode, event in stream:
            with _lock:
                if mode == "custom":
                    if event["tool"] not in progress["tools_used"]:
                        progress["tools_used"].append(event["tool"])
                elif inside:
                    pass  # the agent's own inner steps are not shown
                elif "result" not in event:  # a node started
                    progress["running"].append(event["name"])
                else:  # a node finished
                    name = event["name"]
                    if name in progress["running"]:
                        progress["running"].remove(name)
                    if name == "classify_email" and not event["error"]:
                        progress["triaged"] = True
                    # A node paused by interrupt() is waiting, not done.
                    if not event["interrupts"] and not event["error"] and name not in progress["done"]:
                        progress["done"].append(name)
    except Exception as error:
        # The steps finished so far are saved; `retry` continues from there.
        # This is also where a run stopped by the daily cost limit ends: the
        # text of `CostLimitReached` is written for volunteers.
        with _lock:
            progress["error"] = str(error)
    finally:
        with _lock:
            progress["active"] = False
            progress["running"] = []


# ---------------------------------------------------------------------------
# Reading a case
# ---------------------------------------------------------------------------
def case_status(case_id: str) -> str:
    """Where the case stands.

    new                 nothing has happened yet
    running             the assistant is working
    error               the last run stopped with an error
    waiting_for_review  a draft, or facts found in a volunteer's review
                        input, are waiting for a volunteer (see `review_type`)
    reply_sent          a reply was sent; waiting for the sender's answer
    event_confirmed     the confirmation was sent and the event is in the
                        calendar; the conversation may still go on
    event_cancelled     the organiser cancelled, we confirmed it, and the
                        event is no longer in the calendar
    handled_manually    a volunteer rejected the draft and took over
    ignored             the email asks the Kulturraum for nothing (a bill, a
                        payment confirmation, spam): no reply, no draft
    """
    with _lock:
        progress = dict(_progress.get(case_id) or {})
    if progress.get("active"):
        return "running"

    snapshot = get_graph().get_state(config_for(case_id))
    if not snapshot.values:
        return "new"  # also after a run that failed before anything was saved
    if snapshot.interrupts:
        return "waiting_for_review"
    if snapshot.next:  # the graph stopped in the middle without a review
        return "error"
    status = snapshot.values.get("status") or "new"
    # Cases saved before replies were "sent" still carry the old name.
    return "reply_sent" if status == "reply_approved" else status


def event_status(case_id: str, state: dict | None = None) -> str | None:
    """The overall status of the case's event, whatever the conversation does.

    confirmed           the event is in the calendar; the checks found
                        everything in order
    confirmed_by_staff  the event is in the calendar because a volunteer said
                        "confirm it" (`decided_by` is "staff"), even though a
                        check still had doubts
    cancelled           the organiser cancelled it and we confirmed that
    None                not in the calendar (still in planning, declined, or
                        not an event)

    Read from the calendar itself, so an event deleted there by hand is no
    longer confirmed. `case_status` says where the conversation stands; after
    the confirmation it can go on (e.g. "waiting for review" for a follow-up).
    """
    if state is None:
        state = get_graph().get_state(config_for(case_id)).values
    if state.get("cancellation") == "done":
        return "cancelled"
    if not events_of_case(case_id):
        return None
    return "confirmed_by_staff" if state.get("decided_by") == "staff" else "confirmed"


def review_type(case_id: str) -> str | None:
    """What a paused case waits for, or None if it is not paused:

    draft      the draft (human_review)
    knowledge  the facts found in the volunteer's input (review_knowledge)
    calendar   calendar changes the agent proposes in revise_draft. This
               pause comes from HumanInTheLoopMiddleware, whose request has
               no "type" but lists the proposed calls in "action_requests".
    """
    snapshot = get_graph().get_state(config_for(case_id))
    if not snapshot.interrupts:
        return None
    value = snapshot.interrupts[0].value
    if "action_requests" in value:
        return "calendar"
    return value.get("type", "draft")


def calendar_requests(case_id: str) -> list[dict]:
    """The calendar changes waiting for approval, in the order of the request
    (the answer must list one decision per change, in the same order)."""
    snapshot = get_graph().get_state(config_for(case_id))
    if not snapshot.interrupts or "action_requests" not in snapshot.interrupts[0].value:
        return []
    return [calendar_change_preview(request["args"]) for request in snapshot.interrupts[0].value["action_requests"]]


def node_results(steps: list[str]) -> dict[str, str]:
    """What each node did in the current round: {node: its latest step}.

    Every node adds lines like "check_calendar: ok" to `steps`. A round
    starts when an email is sorted, so only the steps from the last
    "classify_email: ..." on count; the steps before belong to earlier
    emails of the same conversation.
    """
    start = max((i for i, step in enumerate(steps) if step.startswith("classify_email:")), default=0)
    results = {}
    for step in steps[start:]:
        node, _, text = step.partition(": ")
        results[node] = text
    return results


def not_applicable(state: dict) -> list[str]:
    """The nodes this round will not reach, because of what the email is.

    Known once the email is sorted (`path`), and narrowed again by the
    decision: only one of the three drafts is written, and only a
    confirmation leads to the calendar. This mirrors the routers in
    `nodes.py` (`route_by_category`, `route_by_decision`, `route_after_sending`).
    The first short reply is left out for a quick question, and when it was
    sent with an earlier email of the case (`first_reply_needed`).
    """
    skipped = [] if state.get("first_reply_needed", True) else ["auto_response"]
    if state.get("path") == "ignored":  # the run ends right after triage
        return [name for name in get_graph().nodes if name not in ("__start__", "classify_email")]
    if state.get("path") == "general":
        # A cancellation deletes the calendar entries in `add_to_calendar`.
        calendar = [] if state.get("decision") == "cancel" else ["add_to_calendar"]
        return skipped + ["extract_event_details", *CHECKS, "decide", *DRAFTERS, *calendar]
    if state.get("path") != "event":
        return []
    skipped.append("answer_general_request")
    drafter = {
        "confirm": "draft_confirmation",
        "ask_back": "draft_questions",
        "decline": "draft_decline",
    }.get(state.get("decision"))
    if drafter:
        skipped += [name for name in DRAFTERS if name != drafter]
        if drafter != "draft_confirmation":
            skipped.append("add_to_calendar")
    return skipped


def case_view(case_id: str) -> dict:
    """Everything the interface shows about one case, as plain data."""
    status = case_status(case_id)
    state = get_graph().get_state(config_for(case_id)).values
    with _lock:
        progress = dict(_progress.get(case_id) or {})

    # What the diagram shows per node. Taken from the saved state, so it is
    # still there after a restart (`progress` is not). While a new email is
    # being sorted, the saved state describes the round before: show nothing.
    triaged = progress.get("triaged", True)
    results = node_results(state.get("steps", [])) if triaged else {}
    skipped = not_applicable(state) if triaged else []
    running = list(progress.get("running", []))
    # A node that had nothing to do (e.g. no first reply needed) is passed by
    # the run all the same; it is shown as not needed, not as done.
    done = [
        name
        for name in [*results, *progress.get("done", [])]
        if name not in running and name not in skipped
    ]

    # Every date of the event; one the calendar check found taken is "taken".
    taken = rejected_dates(state) if triaged else set()
    sessions = [
        {**session, "taken": session["date"] in taken}
        for session in all_sessions(state.get("event"))
    ]
    planning = status in PLANNING

    # The details as a list, so the interface can show every field, also the
    # empty ones, each with its status (confirmed, in_discussion, missing,
    # optional). A missing detail is also marked "asked" when the draft asks
    # back: `draft_questions` is told to ask for every missing detail.
    event = state.get("event") or {}
    # A detail a check ruled out (e.g. a date that is taken) is "rejected": red.
    asks_back = state.get("decision") == "ask_back" and bool(state.get("draft"))
    rejected = rejected_details(state) if triaged else []
    staff_set = state.get("staff_details") or {}
    # In a change round: the confirmed values, to show what would change.
    confirmed = (state.get("confirmed_event") or {}) if state.get("changing") else {}
    details = []
    for name in DETAIL_NAMES:
        # Not called `status`: that name holds the case's status (returned below).
        detail_state = detail_status(event, name, rejected)
        # Equipment that is not simply there: which items, and an unclear one
        # makes the row orange (a missing one is "rejected": red).
        items = {}
        if name == "equipment" and triaged:
            items = {kind: equipment_with(state, kind) for kind in ("not_available", "unclear", "on_request")}
            if items["unclear"] and detail_state == "confirmed":
                detail_state = "in_discussion"
        details.append({
            "items": items,
            "name": name,
            "value": event.get(name),
            "mandatory": name in MANDATORY_DETAILS,
            "yes_no": name in YES_NO_DETAILS,  # the edit form shows a yes/no choice
            "status": detail_state,
            "asked": asks_back and detail_state == "missing",
            "before": confirmed[name] if name in confirmed and confirmed[name] != event.get(name) else None,
            "by_staff": name in staff_set,  # set by a volunteer ("Edit details")
            "accepted": f"detail:{name}" in (state.get("accepted") or []),  # "Accept"
        })

    return {
        "id": case_id,
        "status": status,
        "event_status": event_status(case_id, state),
        "running": running,
        "done": list(dict.fromkeys(done)),  # each node once, in order
        "results": results,
        "not_applicable": skipped,
        "tools_used": list(progress.get("tools_used", [])),
        "error": progress.get("error"),
        "messages": [
            {"from": "organiser" if m.type == "human" else "kulturraum", "text": m.content}
            for m in state.get("messages", [])
        ],
        "category": state.get("category"),
        "category_reason": state.get("category_reason"),
        "general_check": state.get("general_check"),
        # The case's entry in the calendar, once its event is confirmed.
        "calendar_event": state.get("calendar_event"),
        # Dates of the confirmed event missing in the calendar (read back from
        # it); empty = all arrived: the interface shows the confirmation sign.
        "calendar_missing": calendar_missing(case_id, state),
        # Where the calendar is ("google" or "local"), for that sign.
        "calendar_source": "google" if calendar_store.USE_GOOGLE else "local",
        # A link that opens the Google calendar (None for the local file).
        "calendar_url": calendar_store.calendar_link(),
        # All its entries: an event with several dates has one entry per date.
        "calendar_events": state.get("calendar_events")
        or [e for e in [state.get("calendar_event")] if e],
        "path": state.get("path"),
        # True while the event still has to be confirmed: a new request, or a
        # confirmed event the organiser wants to change (`changing`).
        "in_planning": in_planning(state),
        "changing": bool(state.get("changing")) and in_planning(state),
        # True while a cancellation by the organiser waits to be confirmed.
        "cancelling": cancelling(state),
        # What sending a confirmation will do to the calendar, per date.
        "calendar_plan": calendar_plan(state, events_of_case(case_id))
        if in_planning(state) or cancelling(state)
        else [],
        "acknowledgement": state.get("acknowledgement"),
        # False for a case from before first replies were sent automatically.
        "acknowledgement_sent": was_sent(case_id, state.get("acknowledgement") or ""),
        "details": details,
        "missing": state.get("missing", []),
        "sessions": sessions,
        "series": is_series(state.get("event")),
        # Why staff must decide before the event is confirmed (empty if nothing).
        # Each is {key, text}; `acceptable` lists the keys "Accept" may send
        # now, `accepted` what staff accepted since the last email.
        "staff_reasons": staff_reasons(state) if planning and triaged else [],
        "acceptable": acceptable(state) if status == "waiting_for_review" and triaged else [],
        # Taken dates: ticking them in "Edit details" is red and asks
        # again, because it can double-book the room (`risky_accepts`).
        "taken_dates": taken_dates(state) if triaged else [],
        "risky_accepts": risky_accepts(state) if triaged else [],
        "accepted": state.get("accepted") or [],
        "checks": {
            "values": state.get("values_check"),
            "calendar": state.get("calendar_check"),
            "infrastructure": state.get("infrastructure_check"),
            "past_emails": state.get("past_emails_check"),
        },
        "conflicts": all_conflicts(state),
        "decision": state.get("decision"),
        "uncertain": state.get("uncertain", False),
        "draft": state.get("draft"),
        # Dates in the draft that are over ("13 January 2026"): a warning next
        # to it, because a model may still write a wrong year (`past_dates_in`).
        "draft_past_dates": past_dates_in(state.get("draft"), date.today()),
        "review_type": review_type(case_id),
        "knowledge_notes": state.get("knowledge_notes") or [],
        # Calendar changes waiting for approval, and how many of them can be
        # made at most (more are blocked even if approved).
        "calendar_requests": calendar_requests(case_id),
        "calendar_limit": get("calendar_changes_per_request"),
        # A message for the volunteer next to the draft (e.g. a refused request).
        "review_note": state.get("review_note"),
        # The re-check after a volunteer's input (see `continue_review` in
        # nodes.py): whether this draft comes back from one, the volunteer's
        # notes on the case, and the facts used for this case but not stored
        # as temporary information (the interface warns before sending).
        "rechecked": bool(state.get("recheck")) and status == "waiting_for_review",
        "staff_notes": [note["text"] for note in state.get("staff_notes") or []],
        "unstored_facts": state.get("unstored_facts") or [],
        "steps": state.get("steps", []),
    }


# ---------------------------------------------------------------------------
# Actions
# ---------------------------------------------------------------------------
def _require(case_id: str, *allowed: str) -> None:
    """Refuse an action that does not fit the current status of the case."""
    status = case_status(case_id)
    if status not in allowed:
        raise CaseError(f"Not possible while the case is '{status}'.")


def start(case_id: str, email: dict) -> None:
    """Start a case: feed its first email into the graph.

    The email is marked as read in the mailbox, so the webmail shows that
    the app is working on it.
    """
    _require(case_id, "new")
    mark_read([email["id"]])
    launch(case_id, {"messages": [HumanMessage(email_text(email))]}, new_email=True)


def attach_email(email: dict, case_id: str) -> None:
    """Add an email to an existing case, as the organiser's next message.

    Used for an email that continues a conversation although it was written
    as a new email. From then on the email is shown with that case.
    """
    if case_id == email["id"] or case_for_email(email["id"]) != email["id"]:
        raise CaseError("This email already belongs to a case.")
    if case_status(email["id"]) != "new":
        raise CaseError("This email has already started a case of its own.")
    _require(case_id, *ANSWERED)
    links = _load_links()
    links[email["id"]] = case_id
    _save_links(links)
    mark_read([email["id"]])
    launch(case_id, {"messages": [HumanMessage(email_text(email))]}, new_email=True)


def answer_review(case_id: str, answer: dict, kind: str = "draft") -> None:
    """Continue a paused case: `interrupt()` returns `answer` inside the node.

    `kind` says which pause the answer is for: "draft" (human_review),
    "knowledge" (review_knowledge) or "calendar" (revise_draft: the answer is
    {"decisions": [{"type": "approve"} or {"type": "reject", "message": ...}]},
    one per proposed change, as HumanInTheLoopMiddleware expects).
    """
    _require(case_id, "waiting_for_review")
    if review_type(case_id) != kind:
        raise CaseError("The case is waiting for a different kind of review.")
    if kind == "calendar" and len(answer["decisions"]) != len(calendar_requests(case_id)):
        raise CaseError("Please decide about every proposed calendar change.")
    if kind == "draft":  # "Save details" is checked here
        answer = check_review_answer(get_graph().get_state(config_for(case_id)).values, answer)
    launch(case_id, Command(resume=answer), new_email=False)


def staff_to_decide(case_id: str) -> bool:
    """Does this case wait for a staff decision? (marker in the email list)"""
    if case_status(case_id) not in PLANNING:
        return False
    return bool(staff_reasons(get_graph().get_state(config_for(case_id)).values))


def tentative_holds(except_case: str | None = None) -> list[dict]:
    """Dates held for event requests that are still being planned.

    Worked out from the open cases, nothing is stored: every date the
    organiser asked for (all dates of the event) holds while the case is in
    planning, unless the calendar check found it taken. The new date of a
    confirmed event the organiser wants to move holds too. A declined request,
    a confirmed event (it is in the calendar) and a case handled by hand hold
    nothing. Dates we only offered are not in the event, so they hold nothing.

    Shown in orange in the calendar preview, and given to the calendar check
    of other cases (`get_calendar`), which leaves the decision to staff.
    """
    holds = []
    for email in load_emails():
        case_id = email["id"]
        if case_id == except_case or case_for_email(case_id) != case_id:
            continue
        state = get_graph().get_state(config_for(case_id)).values
        if (
            not state
            or not in_planning(state)
            or state.get("decision") == "decline"
            or case_status(case_id) not in PLANNING
        ):
            continue
        taken = rejected_dates(state)
        title = (state.get("event") or {}).get("title") or email["subject"]
        # Dates already booked for this event need no hold (a change round).
        booked = {(e["date"], e["start"], e["end"]) for e in state.get("calendar_events") or []}
        for session in all_sessions(state.get("event")):
            if (session["date"], session["start"], session["end"]) in booked:
                continue
            if session["date"] and session["date"] not in taken:
                holds.append({**session, "title": title, "case_id": case_id})
    return holds


def open_cases() -> list[dict]:
    """The cases that have started, with what is needed to recognise them."""
    result = []
    for email in load_emails():
        case_id = email["id"]
        if case_for_email(case_id) != case_id:
            continue  # an email added to another case, not a case of its own
        state = get_graph().get_state(config_for(case_id)).values
        if not state:
            continue
        result.append(
            {
                "id": case_id,
                "sender": email["sender"],
                "subject": email["subject"],
                "status": case_status(case_id),
                "event": state.get("event") or {},
                "messages": [m.content for m in state.get("messages", [])],
            }
        )
    return result


def add_reply(case_id: str, text: str) -> None:
    """Add the organiser's answer. The graph starts again on the same thread
    and finds the whole conversation in the saved state."""
    _require(case_id, *ANSWERED)
    launch(case_id, {"messages": [HumanMessage(text)]}, new_email=True)


def retry(case_id: str) -> None:
    """Continue a case whose run stopped with an error, from the last saved step."""
    _require(case_id, "error")
    launch(case_id, None, new_email=False)  # None = continue where it stopped


def reset(case_id: str) -> None:
    """Forget everything about a case, so it can be started from scratch.

    Its emails (the first one and any added later) become unread again in
    the mailbox, as before the case was started.
    """
    _require(case_id, "new", "error", "waiting_for_review", "ignored", *ANSWERED)
    added = [email_id for email_id, case in _load_links().items() if case == case_id]
    mark_read([case_id, *added], read=False)
    get_graph().checkpointer.delete_thread(case_id)
    forget_sent_emails(case_id)
    forget_case_events(case_id)  # also its entry in the calendar
    with _lock:
        _progress.pop(case_id, None)
    # Emails added to this case become independent emails again.
    _save_links({e: c for e, c in _load_links().items() if c != case_id})


def reset_all() -> None:
    """Forget every case, so all emails can be started from scratch.

    Refused while the assistant is working on any case: a running case
    cannot be forgotten halfway through.
    """
    case_ids = {case_for_email(email["id"]) for email in load_emails()}
    if any(case_status(case_id) == "running" for case_id in case_ids):
        raise CaseError("The assistant is still working on a case. Try again when it has finished.")
    for case_id in case_ids:
        if case_status(case_id) != "new":
            reset(case_id)
