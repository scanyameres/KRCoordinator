"""Working on cases: start one, answer a review, add a reply, watch a run.

This is the layer between the graph and whoever uses it (the API in
`app/api.py`, the terminal demo in `app/run_case.py`).

A case is identified by the id of its first email, which is also the graph's
thread_id. Everything about a case is read from the state the graph saved.

Runs happen in the background: `launch` starts the graph in its own thread
and returns at once, and `case_view` can be asked at any moment what the case
looks like and which nodes are running. That is how the interface shows the
graph working, step by step.
"""

import threading
from functools import lru_cache

from langchain_core.messages import HumanMessage
from langgraph.types import Command

from app.planning.graph import build_graph
from app.planning.state import MANDATORY_DETAILS, EventDetails


class CaseError(Exception):
    """An action that does not fit the current status of the case."""


@lru_cache  # build the graph (and open the case database) once
def get_graph():
    return build_graph()


def config_for(case_id: str) -> dict:
    """Every run on the graph must say which thread (case) it belongs to."""
    return {"configurable": {"thread_id": case_id}}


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
    """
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
                    # A node paused by interrupt() is waiting, not done.
                    if not event["interrupts"] and not event["error"] and name not in progress["done"]:
                        progress["done"].append(name)
    except Exception as error:
        # The steps finished so far are saved; `retry` continues from there.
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
    waiting_for_review  a draft is waiting for a volunteer
    reply_approved      a reply was approved; waiting for the organiser
    handled_manually    a volunteer rejected the draft and took over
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
    return snapshot.values.get("status") or "new"


def case_view(case_id: str) -> dict:
    """Everything the interface shows about one case, as plain data."""
    status = case_status(case_id)
    state = get_graph().get_state(config_for(case_id)).values
    with _lock:
        progress = dict(_progress.get(case_id) or {})

    # The details as a list, so the interface can show every field, also the
    # empty ones, and mark the mandatory ones.
    event = state.get("event") or {}
    details = [
        {"name": name, "value": event.get(name), "mandatory": name in MANDATORY_DETAILS}
        for name in EventDetails.model_fields
    ]

    return {
        "id": case_id,
        "status": status,
        "running": list(progress.get("running", [])),
        "done": list(progress.get("done", [])),
        "tools_used": list(progress.get("tools_used", [])),
        "error": progress.get("error"),
        "messages": [
            {"from": "organiser" if m.type == "human" else "kulturraum", "text": m.content}
            for m in state.get("messages", [])
        ],
        "acknowledgement": state.get("acknowledgement"),
        "details": details,
        "missing": state.get("missing", []),
        "checks": {
            "values": state.get("values_check"),
            "calendar": state.get("calendar_check"),
            "infrastructure": state.get("infrastructure_check"),
        },
        "decision": state.get("decision"),
        "uncertain": state.get("uncertain", False),
        "draft": state.get("draft"),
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
    """Start a case: feed its first email into the graph."""
    _require(case_id, "new")
    text = f"From: {email['sender']}\nSubject: {email['subject']}\n\n{email['body']}"
    launch(case_id, {"messages": [HumanMessage(text)]}, new_email=True)


def answer_review(case_id: str, answer: dict) -> None:
    """Continue a paused case: `interrupt()` in human_review returns `answer`."""
    _require(case_id, "waiting_for_review")
    launch(case_id, Command(resume=answer), new_email=False)


def add_reply(case_id: str, text: str) -> None:
    """Add the organiser's answer. The graph starts again on the same thread
    and finds the whole conversation in the saved state."""
    _require(case_id, "reply_approved", "handled_manually")
    launch(case_id, {"messages": [HumanMessage(text)]}, new_email=True)


def retry(case_id: str) -> None:
    """Continue a case whose run stopped with an error, from the last saved step."""
    _require(case_id, "error")
    launch(case_id, None, new_email=False)  # None = continue where it stopped


def reset(case_id: str) -> None:
    """Forget everything about a case, so it can be started from scratch."""
    _require(case_id, "new", "error", "waiting_for_review", "reply_approved", "handled_manually")
    get_graph().checkpointer.delete_thread(case_id)
    with _lock:
        _progress.pop(case_id, None)
