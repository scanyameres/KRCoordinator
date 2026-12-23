"""Nodes of the event-planning graph.

A node is a plain function: it receives the case state and returns the keys it
wants to change. What happens inside differs per node:

    classify_email        one small model call with structured output (triage)
    auto_response         one model call
    answer_general_request  an agent: reads the documents it needs, may look
                          at the calendar, and writes the reply (for emails
                          that are not event requests)
    extract_event_details one model call with structured output
    check_values          one model call with structured output
    check_calendar        an agent: the model calls the calendar tool in a loop
    check_infrastructure  one model call with structured output
    check_past_emails     plain code first: is a past email very similar? Only
                          then an agent searches the past email conversations
                          (RAG) for similar cases, past problems and a reply
                          to build on
    decide                plain Python rules, no model
    draft_...             one model call each
    human_review          no model: pauses the graph and waits for a volunteer
    check_reviewer_input  one model call with structured output: does the
                          volunteer's input contain new or contradicting facts?
    review_knowledge      no model: pauses again so the volunteer keeps,
                          updates or discards those facts
    revise_draft          an agent: rewrites the draft, and changes the
                          calendar if the volunteer asked for that
    send_reply            no model: "sends" the approved reply (simulated)
    add_to_calendar       no model: puts a confirmed event into the calendar

The models produce data and text; the path through the graph is decided by
plain code (`classify_email` picks the path, `route_by_category`, `decide`,
`route_by_decision`, `human_review`, `route_after_sending`).
"""

from datetime import date, timedelta
from typing import Literal

from langchain.agents import create_agent
from langchain.agents.middleware import HumanInTheLoopMiddleware, ToolCallLimitMiddleware
from langchain.agents.structured_output import ToolStrategy
from langchain_core.messages import AIMessage
from langchain_core.runnables import RunnableConfig
from langgraph.graph import END
from langgraph.types import Command, interrupt

from app import calendar_store
from app.settings import (
    CALENDAR_DOCS,
    GENERAL_DOCS,
    INFRASTRUCTURE_DOCS,
    PAST_EMAILS_DOCS,
    REVIEW_DOCS,
    VALUES_DOCS,
    get,
    prompt,
)
from app.emails import send_email
from app.llm import get_model
from app.planning import past_emails
from app.planning.knowledge import (
    change_calendar,
    describe_calendar_change,
    document_topics,
    get_calendar,
    load_info,
    read_document,
)
from app.planning.memory import add_fact
from app.planning.state import (
    CaseState,
    CheckResult,
    EventDetails,
    GeneralAnswer,
    KnowledgeNotes,
    PastEmailsCheck,
    Revision,
    DETAIL_NAMES,
    all_sessions,
    apply_staff_details,
    dates_in_future,
    detail_status,
    missing_details,
    unsettled_details,
)
from app.triage import EVENT, NOT_RELEVANT, classify_conversation

# Which documents each step reads (VALUES_DOCS etc.) is set in `app/settings.py`.


# ---------------------------------------------------------------------------
# Prompts: all of them are settings (`app/settings.py`), editable on the admin
# page. `prompt("name", ...)` returns the current text with its placeholders
# filled in.
# ---------------------------------------------------------------------------


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------
def conversation_text(state: CaseState) -> str:
    """Render the conversation for a prompt, one tagged block per email.

    What volunteers said about the case in their reviews (`staff_notes`)
    comes right after the email it was said about, in a <staff_note> block.
    The `guard` prompt tells every model that staff notes are trusted and
    prevail over the documents for this case, unlike the emails.
    """
    notes_after: dict[int, list[str]] = {}
    for note in state.get("staff_notes") or []:
        notes_after.setdefault(note["after"], []).append(note["text"])
    blocks = []
    for number, message in enumerate(state["messages"], start=1):
        sender = "organiser" if message.type == "human" else "kulturraum"
        blocks.append(f'<email from="{sender}">\n{message.content}\n</email>')
        for text in notes_after.get(number, []):
            blocks.append(f"<staff_note>\n{text}\n</staff_note>")
    return "\n\n".join(blocks)


def agent_limit() -> dict:
    """The run config of an agent: at most `agent_step_limit` steps (a setting).

    An agent that needs more steps stops with an error; the case then shows
    it, and a volunteer can try again.
    """
    return {"recursion_limit": get("agent_step_limit")}


def check_system_prompt(task: str, docs: tuple[str, ...]) -> str:
    """Build the system prompt of one check, with the documents it reads.

    `task` is the name of the check's prompt setting, e.g. "values_task".
    """
    intro = prompt("check_intro", today=date.today().isoformat())
    return f"{intro}\n\n{prompt(task)}\n\n{prompt('guard')}\n\n<kulturraum_info>\n{load_info(*docs)}\n</kulturraum_info>"


def run_structured_check(task: str, docs: tuple[str, ...], state: CaseState) -> dict:
    """One model call that must answer with a `CheckResult`."""
    model = get_model().with_structured_output(CheckResult, method="function_calling")
    result = model.invoke(
        [
            {"role": "system", "content": check_system_prompt(task, docs)},
            {"role": "user", "content": conversation_text(state)},
        ]
    )
    return result.model_dump()


def on_event_path(state: CaseState) -> bool:
    """True if this run goes through the event checks (see `classify_email`)."""
    # Cases saved before `path` existed took the event path for event requests.
    path = state.get("path") or ("event" if state.get("category") == EVENT else "general")
    return path == "event"


def entry_text(event: dict) -> str:
    """One calendar entry as a short text, e.g. "2027-01-23 19:00-21:00 Lesung"."""
    return f"{event['date']} {event['start']}-{event['end']} {event['title']}"


def entries_text(state: CaseState) -> str:
    """All calendar entries of the case, with their ids, or "none"."""
    entries = state.get("calendar_events") or [e for e in [state.get("calendar_event")] if e]
    return "; ".join(f"{entry_text(e)} [id {e['id']}]" for e in entries) or "none"


def sessions_text(event: dict | None) -> str:
    """The dates of the event, one per line, for the prompts."""
    lines = [
        f"- {s['date'] or 'date open'} {s['start'] or '?'}-{s['end'] or '?'}"
        for s in all_sessions(event)
    ]
    return "\n".join(lines) or "none yet"


def overlaps(start: str, end: str, other_start: str, other_end: str) -> bool:
    """True if two time ranges (HH:MM) on the same day overlap.

    An end before the start means the event runs past midnight. Touching
    ranges (one ends at 13:00, the other starts at 13:00) do not overlap.
    """
    def until(s: str, e: str) -> str:
        return e if e > s else "24:00"

    return start < until(other_start, other_end) and other_start < until(start, end)


def clashes_text(state: CaseState, case_id: str) -> str:
    """For each date of the event: what it clashes with in the calendar.

    Plain code, given to the calendar check with the request. Small models
    sometimes misread times ("booked 10:00-13:00, so 14:00-16:00 does not
    fit"), and one wrong 'problem' sends the organiser new questions. The
    model still looks up the calendar itself to suggest free dates.
    """
    # Imported here: cases.py imports this module through the graph.
    from app.planning.cases import tentative_holds

    booked = [e for e in calendar_store.load_events() if e.get("case_id") != case_id]
    holds = tentative_holds(except_case=case_id)
    lines = []
    for s in all_sessions(state.get("event")):
        if not (s["date"] and s["start"] and s["end"]):
            continue
        found = [
            f"{e['start']}-{e['end']} {e['title']}"
            for e in booked
            if e["date"] == s["date"] and overlaps(s["start"], s["end"], e["start"], e["end"])
        ] + [
            f"{h['start'] or '?'}-{h['end'] or '?'} tentative hold"
            for h in holds
            if h["date"] == s["date"]
            and (not (h["start"] and h["end"]) or overlaps(s["start"], s["end"], h["start"], h["end"]))
        ]
        result = "clashes with " + "; ".join(found) if found else "free at that time"
        lines.append(f"- {s['date']} {s['start']}-{s['end']}: {result}")
    return "\n".join(lines) or "no date with start and end time yet"


def rejected_dates(state: CaseState) -> set[str]:
    """The dates of the event that the calendar check found taken.

    The check names the first date as "date" and any later one by the date
    itself (see the prompt `calendar_task`). Nothing, if staff accepted the
    dates or the calendar check ("Accept" in the right column).
    """
    if accepted(state, "detail:date") or accepted(state, "check:calendar_check"):
        return set()
    names = set((state.get("calendar_check") or {}).get("rejected_details", []))
    sessions = all_sessions(state.get("event"))
    if "date" in names and sessions:
        names.add(sessions[0]["date"])
    return {s["date"] for s in sessions if s["date"] in names}


def is_series(event: dict | None) -> bool:
    """A regular event (e.g. monthly), not a one-off or an event in a few parts."""
    event = event or {}
    several = len(all_sessions(event)) > 1 or event.get("series_open_ended")
    return bool(event.get("regular") and several)


STAFF_MARK = "staff to decide:"  # how a check's notes start when staff must decide


def accepted(state: CaseState, key: str) -> bool:
    """Did staff accept this doubt ("Accept" in the right column)?

    Keys: "detail:<name>" (a detail in discussion or ruled out), "check:<name>"
    (everything a check doubted: its problem, its low confidence, its note for
    staff), and the keys of `staff_items` ("series", "far_ahead", ...).
    Cleared with every new email (`classify_email`).
    """
    return key in (state.get("accepted") or [])


def staff_items(state: CaseState) -> list[dict]:
    """Why staff must decide on this case before it is confirmed, in plain words:
    a list of {"key", "text"}, before any "Accept" (see `staff_reasons`).

    Plain code over what is known: a regular series, a date far ahead, a
    check that left something to staff (e.g. more than 40/25 people, or a date
    held for another request), and facts used only for this case. Empty on the
    general path and once the event is in the calendar.

    Also the doubts that no longer hold up a confirmation by themselves
    (see `decide`): a check that is not sure ("missing_info"), a later email
    that disagrees with a value staff set, and an organiser who has already
    been asked back several times (`question_rounds_to_staff`). Staff then
    tick each point in "Edit details" (right column) to accept it, or settle it there.
    The key says what accepting the item covers.
    """
    if not on_event_path(state) or state.get("calendar_event"):
        return []
    event = state.get("event") or {}
    sessions = [s for s in all_sessions(event) if s["date"]]
    items = []

    def add(key: str, text: str) -> None:
        items.append({"key": key, "text": text})

    if is_series(event):
        if event.get("series_open_ended"):
            add("series", f"Regular event ({event.get('recurrence')}) without an end date: the organiser is asked until when.")
        else:
            add(
                "series",
                f"Regular event ({event.get('recurrence')}): {len(sessions)} dates, "
                f"{sessions[0]['date']} to {sessions[-1]['date']}. Staff approve the series.",
            )
    months = get("review_months_ahead")
    limit = (date.today() + timedelta(days=round(months * 30.5))).isoformat()
    late = [s["date"] for s in sessions if s["date"] > limit]
    if late:
        add("far_ahead", f"Dates more than {months} months ahead: {', '.join(late)}.")
    for name in ("values_check", "calendar_check", "infrastructure_check"):
        notes = ((state.get(name) or {}).get("notes") or "").strip()
        label = name.replace("_check", "").capitalize()
        if notes.lower().startswith(STAFF_MARK):
            add(f"check:{name}", f"{label} check: {notes[len(STAFF_MARK):].strip()}")
        # The calendar check's "missing_info" is about dates, which plain code
        # already tracks as missing details; the other two are real doubts.
        elif name != "calendar_check" and (state.get(name) or {}).get("status") == "missing_info":
            add(f"check:{name}", f"{label} check is not sure: {notes}")
    if facts := state.get("unstored_facts"):
        add("unstored_facts", "Used only for this case, not stored: " + " | ".join(facts))
    for conflict in state.get("staff_detail_conflicts") or []:
        add(f"conflict:{conflict.split(':')[0]}", conflict)
    rounds = state.get("questions_sent") or 0
    if rounds >= get("question_rounds_to_staff"):
        add(
            "question_rounds",
            f"The organiser has been asked back {rounds} times. Please check whether the open "
            "points are really open: accept them, correct the details on the right, or confirm the event.",
        )
    return items


def staff_reasons(state: CaseState) -> list[dict]:
    """The items of `staff_items` that staff have not accepted yet."""
    return [item for item in staff_items(state) if not accepted(state, item["key"])]


def checks_text(state: CaseState) -> str:
    """Render the missing details and the check results for the drafting prompts."""
    if not on_event_path(state):  # general path: only the agent's notes
        lines = [f"Notes from reading the Kulturraum documents: {state['general_check']['notes']}"]
        if conflicts := all_conflicts(state):
            lines.append(f"{prompt('conflicts_note')} " + " | ".join(conflicts))
        return "\n".join(lines)

    missing = ", ".join(state["missing"]) or "none"
    unsettled = ", ".join(state.get("in_discussion") or []) or "none"
    rejected = ", ".join(rejected_details(state)) or "none"
    lines = [
        f"Dates of the event:\n{sessions_text(state.get('event'))}",
        f"Agreed details (never ask to confirm them again): {agreed_text(state)}",
        f"Missing mandatory details: {missing}",
        f"Mandatory details not settled yet: {unsettled}",
        f"Proposed details that do not work (see the checks): {rejected}",
    ]
    for name in ("values_check", "calendar_check", "infrastructure_check"):
        check = state[name]
        lines.append(f"{name} ({check['status']}): {check['notes']}")
    lines += past_emails_text(state)
    conflicts = all_conflicts(state)
    if conflicts:
        lines.append(f"{prompt('conflicts_note')} " + " | ".join(conflicts))
    return "\n".join(lines)


def agreed_text(state: CaseState) -> str:
    """The details that have a clear value, e.g. "start_time 14:00; end_time 16:00".

    Given to the drafters, so a reply does not ask the organiser to confirm
    again what they already said (that kept cases in a loop of questions).
    The yes/no defaults (open, free) are left out: they are never asked.
    """
    event = state.get("event") or {}
    rejected = rejected_details(state)
    agreed = [
        f"{name} {event[name]}"
        for name in DETAIL_NAMES
        if detail_status(event, name, rejected) == "confirmed" and not isinstance(event[name], bool)
    ]
    return "; ".join(agreed) or "none"


def past_emails_text(state: CaseState) -> list[str]:
    """The lines about the past emails for the drafting prompts (none if the
    check was skipped)."""
    check = state.get("past_emails_check")
    if not check or check.get("skipped"):
        return []
    lines = [f"past_emails_check ({check['status']}): {check['notes']}"]
    if reply := check.get("reusable_reply"):
        lines.append(
            f"{prompt('earlier_reply_note')}\n"
            f"<earlier_reply date=\"{reply['date']}\">\n{reply['text']}\n</earlier_reply>"
        )
    return lines


def skipped_check(notes: str) -> dict:
    """The result of a past-emails check that did not run, for the interface.

    "skipped" tells the interface, the drafters and `decide` to ignore it.
    """
    return {
        "status": "ok", "notes": notes, "confidence": 1.0, "conflicts": [],
        "similar": [], "reusable_reply": None, "skipped": True,
    }


def all_conflicts(state: CaseState) -> list[str]:
    """The disagreements between sources found on the path this case took.
    A check staff accepted ("Accept") is left out: they looked at it."""
    if on_event_path(state):
        names = ("values_check", "calendar_check", "infrastructure_check", "past_emails_check")
    else:
        names = ("general_check",)
    # .get: cases saved before this field existed have no "conflicts" key.
    return [
        c
        for name in names
        if not accepted(state, f"check:{name}")
        for c in (state.get(name) or {}).get("conflicts", [])
    ]


def rejected_details(state: CaseState) -> list[str]:
    """The event details the three checks ruled out, each once.

    The past-emails check is left out: old emails inform, they do not decide.
    Names that are not event details (a model's typo) are dropped.
    Date and times are only ruled out by the calendar check: the other two
    checks sometimes misread bookings, and the room is not their job.
    What staff accepted (the detail, or the whole check) is left out.
    """
    if not on_event_path(state):
        return []
    names = [
        name
        for check in ("values_check", "calendar_check", "infrastructure_check")
        if not accepted(state, f"check:{check}")
        # .get: cases saved before this field existed have no such key.
        for name in (state.get(check) or {}).get("rejected_details", [])
        if check == "calendar_check" or name not in DATE_AND_TIMES
    ]
    return [
        name for name in dict.fromkeys(names)
        if name in DETAIL_NAMES and not accepted(state, f"detail:{name}")
    ]


DATE_AND_TIMES = ("date", "start_time", "end_time")


def blocking_problems(state: CaseState) -> list[str]:
    """The checks whose "problem" holds up a confirmation.

    A "problem" of the values or the room check that only rules out the date
    or times is left out: dates are the calendar check's job (see
    `rejected_details`). "missing_info" never blocks (it goes to staff, see
    `staff_reasons`): missing and unsettled details are worked out by code.
    A check staff accepted ("Accept" in the right column) never blocks.
    """
    found = []
    for name in ("values_check", "calendar_check", "infrastructure_check"):
        check = state[name]
        if check["status"] != "problem" or accepted(state, f"check:{name}"):
            continue
        rejected = set(check.get("rejected_details", []))
        if name != "calendar_check" and rejected and rejected <= set(DATE_AND_TIMES):
            continue
        found.append(name)
    return found


def write_draft(task: str, state: CaseState) -> str:
    """One model call that writes the reply for the given task (a prompt setting).

    During a re-check after a change request (`recheck` is "revise"), the
    volunteer's request is added, so wording wishes ("shorter") still hold.
    """
    request = ""
    if state.get("recheck") == "revise" and state.get("feedback"):
        request = f"\n\nThe volunteer also asked (follow it): {state['feedback']}"
    response = get_model().invoke(
        [
            {"role": "system", "content": f"{prompt('draft_system')}\n\n{prompt('guard')}"},
            {
                "role": "user",
                "content": (
                    f"Conversation so far:\n{conversation_text(state)}\n\n"
                    f"What we found:\n{checks_text(state)}\n\n"
                    f"Your task: {prompt(task)}{request}"
                ),
            },
        ]
    )
    return response.content.strip()


def calendar_agent():
    """An agent that can call the calendar tool as often as it needs.

    Built for every run, because its prompt contains today's date and the
    staff's notes (temporary information), which both change.
    """
    return create_agent(
        model=get_model(),
        tools=[get_calendar],
        system_prompt=check_system_prompt("calendar_task", CALENDAR_DOCS),
        response_format=ToolStrategy(CheckResult),  # final answer must be a CheckResult
    )


def general_agent(state: CaseState):
    """An agent that reads the documents it needs and answers a general email."""
    system = prompt(
        "general_system",
        category=state["category"],
        topics=", ".join(document_topics()),
        draft_rules=prompt("draft_system"),
        today=date.today().isoformat(),
    )
    if state.get("calendar_event"):  # a later email about a confirmed event
        system += "\n\n" + prompt("follow_up", entry=entries_text(state))
    return create_agent(
        model=get_model(),
        tools=[read_document, get_calendar, past_emails.search_past_emails],
        system_prompt=f"{system}\n\n{prompt('guard')}\n\n<kulturraum_info>\n{load_info(*GENERAL_DOCS)}\n</kulturraum_info>",
        response_format=ToolStrategy(GeneralAnswer),  # final answer must be a GeneralAnswer
    )


def tool_steps(node: str, output: dict) -> list[str]:
    """List the tool calls an agent made, so the volunteer can follow them."""
    steps = []
    # What each tool call answered, by the id of the call.
    results = {m.tool_call_id: str(m.content) for m in output["messages"] if m.type == "tool"}
    for message in output["messages"]:
        for call in getattr(message, "tool_calls", []):
            args = call["args"]
            if call["name"] == "get_calendar":
                steps.append(
                    f"{node}: looked up the calendar from "
                    f"{args.get('start_date')} to {args.get('end_date')}"
                )
            elif call["name"] == "read_document":
                steps.append(f"{node}: read the document {args.get('topic')}")
            elif call["name"] == "search_past_emails":
                sender = f" (sender: {args['sender']})" if args.get("sender") else ""
                steps.append(f"{node}: searched past emails for \"{args.get('query')}\"{sender}")
            elif call["name"] == "change_calendar":
                what = args.get("title") or f"event {args.get('event_id')}"
                step = f"{node}: calendar, {args.get('action')} {what}"
                result = results.get(call["id"], "")
                if result.startswith(REJECTED):
                    step += " (rejected by the volunteer)"
                elif not calendar_changed(result):
                    step += " (NOT done: blocked or failed)"
                steps.append(step)
    return steps


# How HumanInTheLoopMiddleware answers the model for a rejected tool call.
REJECTED = "User rejected the tool call"


def calendar_changed(result: str) -> bool:
    """True if this answer of `change_calendar` reports a change that was made.

    The tool answers "Added: ...", "Updated: ..." or "Deleted: ...". Anything
    else is an error text, or the message of the middleware that blocks calls
    beyond the limit.
    """
    return result.startswith(("Added:", "Updated:", "Deleted:"))


# ---------------------------------------------------------------------------
# Nodes
# ---------------------------------------------------------------------------
def classify_email(state: CaseState, config: RunnableConfig) -> dict:
    """Triage: what is the conversation about, and which path does this run take?

    One small model call sorts the conversation. Plain code then picks the
    path: a request to host an event takes the event path (details, checks,
    decision), unless the event is already confirmed and in the calendar.
    Then the planning is done, and the email is answered like any other
    question. This is what keeps a confirmed event from being checked and
    confirmed again with every further email.

    Scope check: an email that asks the Kulturraum for nothing (a payment
    confirmation, a bill, spam: `not_relevant`) takes no path at all. The
    case is marked "ignored" and the run ends (`route_after_triage`).
    """
    result = classify_conversation(conversation_text(state))
    if result.category == NOT_RELEVANT:
        # Scope check: nothing to answer. The run ends here (`route_after_triage`).
        return {
            "category": result.category,
            "category_reason": result.reason,
            "path": "ignored",
            "status": "ignored",
            "first_reply_needed": False,
            "steps": [f"classify_email: {result.category} (ignored: no reply, no draft)"],
        }
    # The thread_id of the run is the id of the case.
    entries = calendar_store.events_of_case(config["configurable"]["thread_id"])
    entry = entries[0] if entries else None
    path = "event" if result.category == EVENT and entry is None else "general"

    step = f"classify_email: {result.category}"
    if entry and result.category == EVENT:
        step += " (event already confirmed: answered as a follow-up)"
    return {
        "category": result.category,
        "category_reason": result.reason,
        "calendar_event": entry,
        "calendar_events": entries,
        "path": path,
        # A first short reply goes out once per case, and only if the answer
        # will take the team some days (not for a quick question).
        "first_reply_needed": result.needs_time and not state.get("acknowledgement"),
        # A new email starts a normal round, never a re-check.
        "recheck": None,
        "decision_before": None,
        "changes_case": None,
        "staff_decision": None,
        # A new email may change what staff accepted: everything is judged
        # again. (Values staff typed in, `staff_details`, stay.)
        "accepted": None,
        "steps": [step],
    }


def route_after_triage(state: CaseState) -> Literal["auto_response", "__end__"]:
    """Router of the conditional edge after `classify_email`.

    An email that asks the Kulturraum for nothing (`not_relevant`: a payment
    confirmation, a bill, spam) ends the run at once: the case shows as
    "ignored" and a volunteer deals with it outside the tool. Every other
    email goes on ("__end__" is LangGraph's name for END).
    """
    if state["path"] == "ignored":
        return "__end__"
    return "auto_response"


def route_by_category(
    state: CaseState,
) -> Literal["extract_event_details", "answer_general_request"]:
    """Router of the conditional edge after `auto_response`.

    A request to host an event goes through the event checks. Everything else
    is answered from the Kulturraum documents (`classify_email` set the path).
    """
    if state["path"] == "event":
        return "extract_event_details"
    return "answer_general_request"


def answer_general_request(state: CaseState) -> dict:
    """Answer an email that is not an event request, or that follows up on a
    confirmed event.

    The agent decides which documents to read, and whether to look at the
    calendar. Its reply becomes the draft; a volunteer reviews it like any
    other draft. The draft is flagged as uncertain if the agent says a person
    must decide, is not sure, or found sources that disagree.
    """
    output = general_agent(state).invoke(
        {"messages": [{"role": "user", "content": conversation_text(state)}]}, agent_limit()
    )
    answer = output["structured_response"].model_dump()
    draft = answer.pop("reply").strip()

    uncertain = (
        answer["needs_human"]
        or answer["confidence"] < get("confidence_threshold")
        or bool(answer["conflicts"])
    )
    summary = "needs a person" if answer["needs_human"] else "answered from the documents"
    return {
        "general_check": answer,
        "draft": draft,
        "decision": "answer",
        "uncertain": uncertain,
        "status": "in_review",
        "steps": tool_steps("answer_general_request", output)
        + [f"answer_general_request: {summary}"],
    }


def auto_response(state: CaseState, config: RunnableConfig) -> dict:
    """Thank the sender and say when to expect an answer, and send it at once.

    This is the only email that goes out without a volunteer's review. It is
    sent once per case, and only if `classify_email` found that the answer
    will take the team some days (`first_reply_needed`). For a quick question
    the node does nothing: the real answer is the first reply.

    The text fits any kind of email: it does not assume an event proposal.
    Sending is simulated, as in `send_reply`.
    """
    if not state.get("first_reply_needed"):
        return {}

    response = get_model().invoke(
        [
            {
                "role": "system",
                "content": (
                    f"{prompt('draft_system')}\n\n{prompt('guard')}\n\n{prompt('auto_response_task')}"
                ),
            },
            {"role": "user", "content": conversation_text(state)},
        ]
    )
    text = response.content.strip()
    sent = send_email(config["configurable"]["thread_id"], text)
    return {
        "acknowledgement": text,
        "steps": [f"auto_response: first short reply sent to {sent['to'] or 'the sender'} (simulated)"],
    }


def extract_event_details(state: CaseState) -> dict:
    """Collect the facts about the event and note which mandatory ones are open.

    The model only fills in the `EventDetails` form, including which values
    are not settled yet. Which mandatory details are missing or still in
    discussion is then worked out by plain code (`missing_details`,
    `unsettled_details`).

    Values a volunteer set in the right column (`staff_details`) are laid
    over the model's reading by plain code, so they always hold and count as
    settled, whatever the model reads from the emails.
    """
    model = get_model().with_structured_output(EventDetails, method="function_calling")
    details = model.invoke(
        [
            {
                "role": "system",
                "content": f"{prompt('extract_system', today=date.today().isoformat())}\n\n{prompt('guard')}",
            },
            {"role": "user", "content": conversation_text(state)},
        ]
    ).model_dump()
    # An event is always in the future: a date the model put in the past
    # ("20 January" read as this year's, already over) moves to the next year.
    details, moved = dates_in_future(details, date.today())
    details, differ = apply_staff_details(details, state.get("staff_details"))
    # A detail staff accepted ("Accept") is settled as it stands.
    details["in_discussion"] = [n for n in details.get("in_discussion", []) if not accepted(state, f"detail:{n}")]

    missing = missing_details(details)
    if details.get("series_open_ended"):
        missing.append("end_of_series")  # nothing open-ended: ask until when
    unsettled = unsettled_details(details)
    parts = []
    if missing:
        parts.append(f"missing {', '.join(missing)}")
    if unsettled:
        parts.append(f"in discussion {', '.join(unsettled)}")
    summary = "; ".join(parts) or "all mandatory details confirmed"
    if len(all_sessions(details)) > 1:
        summary += f" ({len(all_sessions(details))} dates)"
    if moved:
        summary += f" (moved into the future: {', '.join(moved)})"
    if staff := state.get("staff_details"):
        summary += f" (set by staff: {', '.join(staff)})"
    return {
        "event": details,
        "missing": missing,
        "in_discussion": unsettled,
        "staff_detail_conflicts": differ,
        "steps": [f"extract_event_details: {summary}"],
    }


def check_values(state: CaseState) -> dict:
    """Step 2: does the event fit the rules and values?"""
    result = run_structured_check("values_task", VALUES_DOCS, state)
    return {"values_check": result, "steps": [f"check_values: {result['status']}"]}


def check_calendar(state: CaseState, config: RunnableConfig) -> dict:
    """Step 3: is the room free? The agent looks the dates up in the calendar.

    Whether a date clashes is worked out by plain code first (`clashes_text`)
    and given to the agent, which trusts it for the times.
    """
    clashes = clashes_text(state, config["configurable"]["thread_id"])
    request = (
        f"{conversation_text(state)}\n\nDates of the event:\n{sessions_text(state.get('event'))}"
        f"\n\nClashes worked out by code from the calendar (correct, trust them for the times):\n{clashes}"
    )
    output = calendar_agent().invoke({"messages": [{"role": "user", "content": request}]}, agent_limit())
    result = output["structured_response"].model_dump()
    steps = tool_steps("check_calendar", output) + [f"check_calendar: {result['status']}"]
    return {"calendar_check": result, "steps": steps}


def check_infrastructure(state: CaseState) -> dict:
    """Step 3: can the room and equipment cover the event's needs?"""
    result = run_structured_check("infrastructure_task", INFRASTRUCTURE_DOCS, state)
    return {
        "infrastructure_check": result,
        "steps": [f"check_infrastructure: {result['status']}"],
    }


def check_past_emails(state: CaseState) -> dict:
    """Step 2: what do the past email conversations say about this request?

    First a quick test in plain code, without a model: is any email of this
    case very similar to a past email (`past_emails.best_match`, one embedding
    call)? Only then does an agent search the past conversations (RAG,
    `planning/past_emails.py`) as often as it needs: similar events, problems
    that came up, how the team decided, and an earlier reply the new one can
    build on. The model only points at that reply; its exact text is fetched
    from the file by code.

    Skipped if nothing is similar enough (`past_email_similarity`, a setting)
    or the search is not set up: the other three checks carry the decision
    either way.
    """
    if not past_emails.available():
        notes = "The search over past emails is not set up (no index)."
        return {
            "past_emails_check": skipped_check(notes),
            "steps": ["check_past_emails: skipped (search over past emails not set up)"],
        }

    organiser_emails = [m.content for m in state["messages"] if m.type == "human"]
    best = past_emails.best_match(organiser_emails)
    needed = get("past_email_similarity")
    if best is None or best["score"] < needed:
        found = f"{best['title']}, {best['score']:.2f}" if best else "none"
        return {
            "past_emails_check": skipped_check(
                f"No similar past conversation. Most similar: {found}; needed: {needed:.2f}."
            ),
            "steps": [f"check_past_emails: skipped, nothing similar enough (best: {found}; needed {needed:.2f})"],
        }

    agent = create_agent(
        model=get_model(),
        tools=[past_emails.search_past_emails],
        system_prompt=check_system_prompt("past_emails_task", PAST_EMAILS_DOCS),
        response_format=ToolStrategy(PastEmailsCheck),  # final answer must be a PastEmailsCheck
    )
    output = agent.invoke(
        {"messages": [{"role": "user", "content": conversation_text(state)}]}, agent_limit()
    )
    result = output["structured_response"].model_dump()

    steps = tool_steps("check_past_emails", output)
    pointer = result.pop("reply_to_reuse")
    result["reusable_reply"] = None
    if pointer:
        reply = past_emails.reply_text(pointer["thread_id"], pointer["position"])
        if reply:
            result["reusable_reply"] = {**reply, "why": pointer["why"]}
        else:  # the model pointed at something that is not a Kulturraum reply
            steps.append(
                f"check_past_emails: ignored reply {pointer['thread_id']} #{pointer['position']} (not found)"
            )
    found = f"{len(result['similar'])} similar"
    if result["reusable_reply"]:
        found += ", a reply to build on"
    steps.insert(0, f"check_past_emails: similar past conversation found ({best['title']}, {best['score']:.2f})")
    steps.append(f"check_past_emails: {result['status']} ({found})")
    return {"past_emails_check": result, "steps": steps}


def decide(state: CaseState) -> dict:
    """Combine the missing details and the three checks into one decision.

    Plain rules, no model:
      - decline   if the values check found a problem;
      - ask back  if a mandatory detail is missing or still in discussion,
                  a check ruled out a proposed detail, or a check found a
                  problem (`blocking_problems`);
      - confirm   otherwise.
    A check that is only not sure ("missing_info") does not ask the
    organiser again: the missing and unsettled details are worked out by
    code, and the check's doubt goes to staff (`staff_reasons`). Before, one
    unsure check out of three was enough for another round of questions,
    and cases went round in a loop.
    The draft is flagged as uncertain if a check had low confidence, found
    sources that disagree, or staff must decide something (`staff_reasons`).

    The past-emails check does not change the decision: old emails are
    examples, not rules, and the organiser must not get questions about
    someone else's conversation. It flags the draft as uncertain instead when
    it found something the volunteer should look at.

    Staff words prevail: during a re-check after a volunteer said "confirm
    it" or "decline it" (or wrote a reply that does so; `staff_decision`),
    that is the decision, whatever the checks say (`decided_by` is then
    "staff"; the case later shows "confirmed by staff"). Without it, one check that
    is not sure could turn the volunteer's confirmation back into questions,
    and the event would never reach the calendar. A confirmation still needs
    a date with start and end time, because the calendar entry is made from them.

    What staff accepted in the right column ("Accept": a detail, a check, a
    point for staff; see `accepted`) no longer counts as a doubt here, and a
    confirmation that follows is a staff decision (`decided_by`).
    """
    staff = state.get("staff_decision")
    event = state.get("event") or {}
    has_date = all(event.get(name) for name in DATE_AND_TIMES)
    problems = blocking_problems(state)
    note = ""

    if staff == "decline":
        decision, note = "decline", " (staff decision)"
    elif staff == "confirm" and has_date:
        decision, note = "confirm", " (staff decision)"
    elif staff == "confirm":
        decision, note = "ask_back", " (staff said confirm, but the date or time is not known)"
    elif "values_check" in problems:
        decision = "decline"
    elif state["missing"] or state.get("in_discussion") or rejected_details(state) or problems:
        decision = "ask_back"
    else:
        decision = "confirm"

    # Uncertain: a check is not sure, or the sources disagree with each other.
    # A check staff accepted counts as sure.
    uncertain = any(
        state[name]["confidence"] < get("confidence_threshold")
        for name in ("values_check", "calendar_check", "infrastructure_check")
        if not accepted(state, f"check:{name}")
    )
    uncertain = uncertain or bool(all_conflicts(state)) or bool(staff_reasons(state))
    past = state.get("past_emails_check")
    if past and not past.get("skipped") and not accepted(state, "check:past_emails_check"):
        uncertain = uncertain or past["status"] != "ok" or past["confidence"] < get("confidence_threshold")
    return {
        "decision": decision,
        # A confirmation after staff accepted doubts is a staff decision too.
        "decided_by": "staff" if note == " (staff decision)" or (decision == "confirm" and state.get("accepted")) else "checks",
        "uncertain": uncertain,
        "steps": [f"decide: {decision}{note}" + (" (uncertain)" if uncertain else "")],
    }


def route_by_decision(
    state: CaseState,
) -> Literal["draft_confirmation", "draft_questions", "draft_decline", "human_review"]:
    """Router of the conditional edge after `decide`: pick the drafter.

    After a re-check (the volunteer's input changed the case) the text the
    volunteer already has is kept and goes straight back to the review:
      edit     always: it is the volunteer's own version;
      revise   if the decision stayed the same: the rewritten draft fits.
    If a rewrite changed the decision (e.g. from asking back to confirming),
    the matching drafter writes a new draft, following the request as well.
    """
    recheck = state.get("recheck")
    if recheck == "edit" or (recheck == "revise" and state["decision"] == state.get("decision_before")):
        return "human_review"
    return {
        "confirm": "draft_confirmation",
        "ask_back": "draft_questions",
        "decline": "draft_decline",
    }[state["decision"]]


def draft_confirmation(state: CaseState) -> dict:
    """Step 7: confirm the event and announce the two documents."""
    return {
        "draft": write_draft("confirm_task", state),
        "status": "in_review",
        "steps": ["draft_confirmation: draft written"],
    }


def draft_questions(state: CaseState) -> dict:
    """Step 4: answer questions and ask for what is missing."""
    return {
        "draft": write_draft("ask_back_task", state),
        "status": "in_review",
        "steps": ["draft_questions: draft written"],
    }


def draft_decline(state: CaseState) -> dict:
    """Step 4: decline an event that does not fit the rules."""
    return {
        "draft": write_draft("decline_task", state),
        "status": "in_review",
        "steps": ["draft_decline: draft written"],
    }


def human_review(
    state: CaseState,
) -> Command[Literal["check_reviewer_input", "send_reply", "extract_event_details", "decide", END]]:
    """Step 5: pause until a volunteer has looked at the draft.

    `interrupt()` stops the graph and hands its argument to the caller. The
    state is saved, so the answer can come minutes or days later. The caller
    continues with `Command(resume=answer)`, and `interrupt()` then returns
    that answer here. The answer is a dict:

        {"action": "approve"}                      send the draft as it is
        {"action": "edit", "text": "..."}          send the volunteer's own text
        {"action": "revise", "text": "feedback"}   let the model rewrite it
        {"action": "reject"}                       the volunteer takes over
        {"action": "details", "details": {...},    "Save details": values set
         "accept": [...]}                          and doubts accepted by staff

    "approve" and "edit" may carry "confirm": False ("Send without
    confirming yet"): a confirmation is sent, but the event does not go into
    the calendar yet (`send_only`, see `route_after_sending`).

    An "edit" or "revise" contains the volunteer's own words, which may hold
    facts about the Kulturraum. They are checked first (`check_reviewer_input`)
    before anything is sent or rewritten.

    "details" comes from a form, not from free text, so no model has to
    understand it (the answer was checked in `cases.answer_review`); see
    `staff_details_review`.

    This node uses `Command` because the next step depends on the answer, which
    only exists inside this function. A conditional edge could not see it.
    """
    answer = interrupt(
        {
            "type": "draft",
            "draft": state["draft"],
            "decision": state["decision"],
            "uncertain": state["uncertain"],
        }
    )
    action = answer["action"]

    if action in ("edit", "revise"):
        return Command(
            update={
                "review_answer": answer,
                "review_note": None,  # a note about the previous answer is outdated
                **RECHECK_OVER,
                "steps": [f"human_review: {action}"],
            },
            goto="check_reviewer_input",
        )

    if action == "approve":
        return continue_review(state, answer, "human_review: draft approved")

    if action == "details":
        return staff_details_review(state, answer.get("details") or {}, answer.get("accept") or [])

    return Command(
        update={
            "draft": None,
            "feedback": None,
            "status": "handled_manually",
            **RECHECK_OVER,
            "steps": ["human_review: draft rejected, handled by a volunteer"],
        },
        goto=END,
    )


# What every answer in the review clears: a re-check that led back to the
# review is over once the volunteer answers again.
RECHECK_OVER = {
    "recheck": None,
    "decision_before": None,
    "changes_case": None,
    "staff_decision": None,
    "send_only": None,
}


def staff_details_review(state: CaseState, changes: dict, accept: list[str]) -> Command:
    """A volunteer pressed "Save details" in the right column.

    Two kinds of input, one or both:
      changes  detail names -> values agreed outside the emails (e.g. on the
               phone); an empty value removes what staff had set for it (the
               model's reading counts again). Kept in `staff_details`.
      accept   ticked doubts, as keys (see `accepted`): staff say they are
               fine. An accepted detail also leaves `in_discussion` at once.

    Both are added as a staff note, so the drafts know they are settled and
    the organiser is not asked about them again. Everything is judged again
    when the next email arrives (see `classify_email`).

    With changed details, the details and checks run again and a new draft is
    written. A changed date or time is then checked afresh: an acceptance of
    the taken date (or of the calendar check) is dropped. With acceptances
    only, just `decide` runs again (no model call, so no new doubts come up).
    """
    staff = {**(state.get("staff_details") or {}), **changes}
    staff = {name: value for name, value in staff.items() if value not in (None, "")}
    if set(changes) & {"date", "start_time", "end_time"}:
        accept = [k for k in accept if k not in ("check:calendar_check", "detail:date", "detail:start_time", "detail:end_time")]
    event = state.get("event") or {}
    names = [key.split(":", 1)[1] for key in accept if key.startswith("detail:")]
    said = [f"{name} {value} is agreed" for name, value in changes.items() if value not in (None, "")]
    texts = {item["key"]: item["text"] for item in staff_items(state)}
    for key in accept:
        kind, name = key.split(":", 1) if ":" in key else (key, "")
        if kind == "detail":
            said.append(f"{name} {event.get(name)} is agreed")
        elif kind == "check":
            said.append(f"the doubts of the {name.replace('_', ' ')} are accepted")
        else:
            said.append(f"accepted: {texts.get(key, key)}")
    update = {
        "staff_details": staff,
        "accepted": list(dict.fromkeys([*(state.get("accepted") or []), *accept])),
        "in_discussion": [n for n in state.get("in_discussion") or [] if n not in names],
        "event": {**event, "in_discussion": [n for n in event.get("in_discussion", []) if n not in names]},
        "review_answer": None,
        "review_note": None,
        **RECHECK_OVER,
        "staff_notes": [staff_note(state, {"action": "details", "text": "Staff decision: " + "; ".join(said) + ". Do not ask about these again."})],
    }
    if changes:
        update["steps"] = [f"human_review: details set by staff ({', '.join(changes)}), checking again"]
        return Command(update=update, goto="extract_event_details")
    update["steps"] = [f"human_review: accepted by staff ({', '.join(accept)})"]
    return Command(update=update, goto="decide")


def can_recheck(state: CaseState) -> bool:
    """A re-check runs the event checks, so only for an event not confirmed yet."""
    return on_event_path(state) and not state.get("calendar_event")


def staff_note(state: CaseState, answer: dict) -> dict:
    """The volunteer's input as a note on the case (see `conversation_text`)."""
    if answer["action"] == "edit":
        text = f"The volunteer's own version of our reply, which holds for this case:\n{answer['text']}"
    else:
        text = answer["text"]
    return {"after": len(state["messages"]), "text": f"{date.today().isoformat()}, volunteer: {text}"}


def continue_review(
    state: CaseState,
    answer: dict,
    step: str,
    changes_case: bool = False,
    staff_decision: str | None = None,
) -> Command:
    """Carry out an approve, edit or revise answer. Used by the three review nodes.

    approve           the draft goes to `send_reply`
    edit              the volunteer's text goes to `send_reply`
    revise            the model rewrites the draft, then it is reviewed again

    The re-check. If the volunteer's input changes the case (`changes_case`,
    judged in `check_reviewer_input`: "35 people is fine", "confirm it", a
    new date), it is kept as a staff note, which prevails over the documents
    for this case. On an event that is not confirmed yet, the details and
    the checks then run again, so the decision (and with it the calendar
    entry after sending) follows what the volunteer said:

    edit     their text becomes the draft -> extract_event_details -> checks
             -> decide -> back to the review with their text, ready to send
    revise   revise_draft rewrites (and may change the calendar) -> the same
             re-check -> back to the review; a new draft only if the decision
             changed (`route_by_decision`)

    `staff_decision` ("confirm" or "decline", from `check_reviewer_input`)
    is kept for the re-check: `decide` follows it instead of the checks.
    """
    done = {"review_answer": None, "knowledge_notes": None}  # the review step is over
    update = {**done, **RECHECK_OVER, "steps": [step]}
    changes_case = changes_case or staff_decision is not None
    recheck = changes_case and can_recheck(state)
    if changes_case:
        update["staff_notes"] = [staff_note(state, answer)]
    if recheck:
        update["recheck"] = answer["action"]
        update["decision_before"] = state.get("decision")
        update["staff_decision"] = staff_decision

    if answer["action"] == "revise":
        return Command(update={**update, "feedback": answer["text"]}, goto="revise_draft")

    final_text = answer["text"] if answer["action"] == "edit" else state["draft"]
    update = {**update, "draft": final_text, "feedback": None}
    if recheck:
        update["steps"] = [step, "re-check: the volunteer's version changes the case, checking again"]
        return Command(update=update, goto="extract_event_details")
    # "Send without confirming yet": the event stays out of the calendar.
    update["send_only"] = answer.get("confirm") is False or None
    return Command(update=update, goto="send_reply")


def route_after_revision(state: CaseState) -> Literal["extract_event_details", "human_review"]:
    """Router of the conditional edge after `revise_draft`: re-check or review."""
    return "extract_event_details" if state.get("recheck") else "human_review"


def send_reply(state: CaseState, config: RunnableConfig) -> dict:
    """Send the reply the volunteer approved, and add it to the conversation.

    Sending is simulated: the reply is stored in `data/sent_emails.json`
    (`app/emails.py`, `send_email`). Connecting the real mailbox later only
    changes that function. The node also receives the run's `config`, because
    the thread_id in it is the id of the case, which says whom to write to.
    """
    sent = send_email(config["configurable"]["thread_id"], state["draft"])
    update = {
        # The sent reply joins the conversation as our message.
        "messages": [AIMessage(state["draft"])],
        "draft": None,
        # A case whose event is in the calendar stays "confirmed".
        "status": "event_confirmed" if state.get("calendar_event") else "reply_sent",
        "unstored_facts": None,
        "steps": [f"send_reply: reply sent to {sent['to'] or 'the sender'} (simulated)"],
    }
    # Count the rounds of questions: after a few, staff look at the case.
    if on_event_path(state) and state.get("decision") == "ask_back":
        update["questions_sent"] = (state.get("questions_sent") or 0) + 1
    return update


def route_after_sending(state: CaseState) -> Literal["add_to_calendar", "__end__"]:
    """Router of the conditional edge after `send_reply`.

    A confirmation that was just sent leads to the calendar; every other
    reply ends the run, and so does "Send without confirming yet"
    (`send_only`). ("__end__" is the value of LangGraph's `END`.)
    """
    if state["decision"] == "confirm" and not state.get("calendar_event") and not state.get("send_only"):
        return "add_to_calendar"
    return END


def add_to_calendar(state: CaseState, config: RunnableConfig) -> dict:
    """Put the confirmed event into the calendar, one entry per date. This
    ends the planning.

    Each entry can later be moved or cancelled on its own (by a change
    request or by hand); the case stays confirmed while one entry is left.

    The entry carries the id of the case, so later emails in this
    conversation are recognised as follow-ups to a confirmed event
    (`classify_email`). The conversation can go on; a volunteer can still
    change or delete the entry.

    Safe to run twice (the "Retry" after a Google error half-way): a date
    this case already has in the calendar is not added again. A date that
    cannot be added is named next to the draft (`review_note`), not only in
    the steps; the right column compares the calendar with the dates too
    (`calendar_missing` in cases.py).
    """
    event = state["event"]
    case_id = config["configurable"]["thread_id"]
    already = {(e["date"], e["start"]): e for e in calendar_store.events_of_case(case_id)}
    added, steps, failed = [], [], []
    # One entry per date: an event in several parts, or a regular series.
    for session in all_sessions(event):
        if (session["date"], session["start"]) in already:  # added by an earlier try
            added.append(already[(session["date"], session["start"])])
            steps.append(f"add_to_calendar: {session['date']} already in the calendar")
            continue
        try:
            entry = calendar_store.add_event(session["date"], session["start"], session["end"], event["title"], case_id=case_id)
        except ValueError as error:  # e.g. a time the model wrote in an odd form
            failed.append(f"{session['date'] or '?'} ({error})")
            steps.append(f"add_to_calendar: {session['date']} not added, please add it by hand ({error})")
            continue
        added.append(entry)
        steps.append(f"add_to_calendar: added {entry_text(entry)}")
    if not added:
        return {"steps": steps or ["add_to_calendar: no date to add, please add it by hand"]}
    update = {
        "calendar_event": added[0],
        "calendar_events": added,
        "status": "event_confirmed",
        "steps": steps,
    }
    update["calendar_failed"] = failed  # shown in the right column until added by hand
    if failed:
        update["review_note"] = "Not in the calendar, please add by hand: " + " | ".join(failed)
    return update


def check_reviewer_input(
    state: CaseState,
) -> Command[
    Literal["review_knowledge", "revise_draft", "send_reply", "human_review", "extract_event_details"]
]:
    """Check the volunteer's edit or change request before anything acts on it.

    1. Scope. The assistant's job is this email and the Kulturraum. A change
       request that asks for something else (investment advice, private
       information, general questions) is not carried out: the case goes back
       to `human_review` with a note, and the writing agent never sees it.
       This is decided here, by a model call that only judges the request, and
       not by the agent that would have to carry it out.
    2. Kulturraum facts. Facts that are new, temporary, or contradict the
       documents go to `review_knowledge`, where the volunteer decides about
       each of them. The volunteer may also be mistaken: a contradiction is
       shown before the reply is sent.
    3. Does the input change the case ("35 people is fine", "confirm it")?
       Then `continue_review` keeps it as a staff note and runs the checks
       again (the re-check).
    If nothing is found, the review simply continues.
    """
    answer = state["review_answer"]
    if answer["action"] == "edit":
        volunteer_input = (
            f"Draft written by the assistant:\n{state['draft']}\n\n"
            f"The volunteer's version, to be sent instead:\n{answer['text']}"
        )
    else:
        volunteer_input = (
            f"Draft written by the assistant:\n{state['draft']}\n\n"
            f"The volunteer's change request:\n{answer['text']}"
        )

    today = date.today()
    system = prompt("review_input_system", today=today.isoformat(), weekday=f"{today:%A}")
    model = get_model().with_structured_output(KnowledgeNotes, method="function_calling")
    found = model.invoke(
        [
            {
                "role": "system",
                "content": f"{system}\n\n{prompt('guard')}\n\n<kulturraum_info>\n{load_info(*REVIEW_DOCS)}\n</kulturraum_info>",
            },
            {
                "role": "user",
                "content": f"Conversation so far:\n{conversation_text(state)}\n\n{volunteer_input}",
            },
        ]
    )
    notes = found.notes

    # Out of scope: only a change request is refused. An edit is the
    # volunteer's own text; the assistant writes nothing for it.
    if found.off_topic and answer["action"] == "revise":
        return Command(
            update={
                "review_answer": None,
                "knowledge_notes": None,
                "review_note": f"Not carried out, it is outside what the assistant does: {found.off_topic}",
                "steps": ["check_reviewer_input: change request refused (off topic)"],
            },
            goto="human_review",
        )

    changes = " (changes the case)" if found.changes_case else ""
    if found.staff_decision:
        changes += f" (staff decision: {found.staff_decision})"
    if not notes:
        return continue_review(
            state,
            answer,
            f"check_reviewer_input: no new facts{changes}",
            found.changes_case,
            found.staff_decision,
        )

    kinds = ", ".join(note.kind for note in notes)
    return Command(
        update={
            "knowledge_notes": [note.model_dump() for note in notes],
            "changes_case": found.changes_case,
            # Kept while the volunteer reviews the facts (`review_knowledge`).
            "staff_decision": found.staff_decision,
            "steps": [f"check_reviewer_input: found {len(notes)} ({kinds}){changes}"],
        },
        goto="review_knowledge",
    )


def review_knowledge(
    state: CaseState,
) -> Command[Literal["human_review", "revise_draft", "send_reply", "extract_event_details"]]:
    """Pause again: the volunteer decides about each fact found in their input.

    The answer is a dict:

        {
            "choices": [  # one per note, in the same order
                {"action": "keep" | "edit" | "discard", "fact": "...", "until": "YYYY-MM-DD" or None},
            ],
            "back_to_draft": False,  # True: "I was wrong", go back to the draft
        }

    "edit" means the volunteer changed the fact's wording or end date before
    keeping it. Every kept fact goes to the long-term memory (`memory.py`),
    with or without an end date; the staff remove it in the interface when it
    no longer holds.
    A fact meant to last is written into the documents by hand.

    "discard" ("Only for this case" in the interface) stores nothing, but
    staff words prevail: the fact still holds for this case, through the
    staff note. Such facts are listed in `unstored_facts`, and the interface
    warns about them before sending. Facts the volunteer confirmed may change
    the checks, so they always lead to a re-check.
    """
    notes = state["knowledge_notes"]
    answer = interrupt({"type": "knowledge", "notes": notes})

    kept = 0
    unstored = list(state.get("unstored_facts") or [])
    for note, choice in zip(notes, answer["choices"]):
        if choice["action"] in ("keep", "edit"):
            add_fact(choice["fact"], choice.get("until") or None)
            kept += 1
        else:
            unstored.append(note["fact"])
    step = f"review_knowledge: kept {kept} of {len(notes)}"

    if answer.get("back_to_draft"):
        # The volunteer's input was wrong: forget it and show the draft again.
        return Command(
            update={
                "review_answer": None,
                "knowledge_notes": None,
                "staff_decision": None,
                "steps": [f"{step}, back to the draft"],
            },
            goto="human_review",
        )
    command = continue_review(
        state, state["review_answer"], step, changes_case=True, staff_decision=state.get("staff_decision")
    )
    command.update["unstored_facts"] = unstored or None
    return command


def case_entries(config: RunnableConfig) -> dict:
    """The case's calendar entries as they are now (the agent may have changed them)."""
    entries = calendar_store.events_of_case(config["configurable"]["thread_id"])
    return {"calendar_event": entries[0] if entries else None, "calendar_events": entries}


def revise_draft(state: CaseState, config: RunnableConfig) -> dict:
    """Follow the volunteer's feedback: rewrite the draft, then review again.

    This is an agent, because the feedback may also ask for a change in the
    calendar ("the Sprachcafé on the 21st is cancelled, delete it"). It is the
    only place where a model can write to the calendar, and it is only reached
    through a volunteer's request that passed the scope check in
    `check_reviewer_input`. Two middlewares guard the calendar: every change
    waits for a volunteer's approval (a third pause, next to `human_review`
    and `review_knowledge`), and the number of changes per request is limited.
    """
    system = f"{prompt('revise_system', today=date.today().isoformat())}\n\n{prompt('draft_system')}\n\n{prompt('guard')}"
    task = (
        f"Conversation so far:\n{conversation_text(state)}\n\n"
        f"What we found:\n{checks_text(state)}\n\n"
        f"This conversation's event in the calendar: {entries_text(state)}\n\n"
        f"Your draft:\n{state['draft']}\n\n"
        f"The volunteer's feedback:\n{state['feedback']}"
    )
    agent = create_agent(
        model=get_model(),
        tools=[get_calendar, change_calendar],
        system_prompt=system,
        response_format=ToolStrategy(Revision),  # final answer must be a Revision
        # Middleware sits between the model and its tools.
        middleware=[
            # Human in the loop: before any change_calendar call runs, the
            # agent pauses (an interrupt, saved by the graph's checkpointer)
            # and a volunteer approves or rejects each proposed change. A
            # rejected change is not made; the model is told so and carries on.
            # On approval the node runs again from its start, and the agent
            # continues from its saved state where it paused.
            HumanInTheLoopMiddleware(
                interrupt_on={
                    "change_calendar": {
                        "allowed_decisions": ["approve", "reject"],
                        "description": describe_calendar_change,
                    }
                }
            ),
            # Counts the calls of change_calendar and blocks them beyond the
            # limit (the model is told so and carries on), even if approved.
            ToolCallLimitMiddleware(
                tool_name="change_calendar",
                run_limit=get("calendar_changes_per_request"),
            ),
        ],
    )
    output = agent.invoke({"messages": [{"role": "user", "content": task}]}, agent_limit())

    # Calendar changes that were asked for but not made (limit, or an error;
    # not those the volunteer rejected): tell the volunteer, next to the draft.
    steps = tool_steps("revise_draft", output)
    not_done = sum("NOT done" in step for step in steps)
    note = None
    if not_done:
        note = (
            f"{not_done} calendar change(s) were not made: at most "
            f"{get('calendar_changes_per_request')} per change request, or the change "
            "failed. See the steps; the calendar can also be edited by hand."
        )
    revision = output["structured_response"]
    return {
        "review_note": note,
        "draft": revision.draft.strip(),
        # The agent may have added, changed or deleted this case's entry.
        **case_entries(config),
        "steps": steps
        + ["revise_draft: draft rewritten" + (", checking again" if state.get("recheck") else "")],
    }
