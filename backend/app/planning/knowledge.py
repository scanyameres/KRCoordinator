"""What the assistant can look up: the Kulturraum's documents and the calendar.

The documents are the real Kulturraum documents, one Markdown file per topic in
`backend/knowledge` (personal phone numbers left out). They are changed on
purpose only: in the repository, or on the admin page (`save_document`, after
two warnings, with a copy of the old text). What the volunteers tell the
assistant during reviews is not written into them: those facts are kept in
the long-term memory (`memory.py`) and reach the prompts like one more
document, "temporary_information" (`load_info`).

The calendar itself is kept in `app/calendar_store.py`; here are the two
tools through which a model reaches it: `get_calendar` (read) and
`change_calendar` (write, only on a volunteer's word). The search over past
emails (RAG) is in `past_emails.py`.
"""

import threading
from datetime import date, datetime, timedelta
from typing import Literal

from langchain_core.runnables import RunnableConfig
from langchain_core.tools import tool
from langgraph.config import get_stream_writer

from app import calendar_store
from app.config import DOCUMENT_HISTORY, KNOWLEDGE_DIR
from app.planning.memory import DOCUMENT_NAME, facts_document
from app.settings import get

_write_lock = threading.Lock()  # two volunteers may save a document at the same time


def load_info(*topics: str) -> str:
    """Return the given Kulturraum documents as one text.

    A topic is the name of a file in `backend/knowledge` without `.md`,
    for example "values". Each document is wrapped in a tag with its name, so
    the model can tell the documents apart and name its source.
    "temporary_information" is not a file: it is the list of facts in the
    long-term memory, without those whose end date has passed.
    """
    parts = []
    for topic in topics:
        if topic == DOCUMENT_NAME:
            text = facts_document()
        else:
            text = (KNOWLEDGE_DIR / f"{topic}.md").read_text(encoding="utf-8")
        parts.append(f'<document name="{topic}">\n{text}\n</document>')
    return "\n\n".join(parts)


def document_topics() -> list[str]:
    """The names of all Kulturraum documents, e.g. "values"."""
    return sorted(path.stem for path in KNOWLEDGE_DIR.glob("*.md"))


def document_list() -> list[dict]:
    """Every document with its size and when it was last changed, for the admin page."""
    result = []
    for topic in document_topics():
        path = KNOWLEDGE_DIR / f"{topic}.md"
        text = path.read_text(encoding="utf-8")
        result.append({
            "name": topic,
            "characters": len(text),
            "lines": len(text.splitlines()),
            "changed": datetime.fromtimestamp(path.stat().st_mtime).isoformat(timespec="minutes"),
        })
    return result


def document_text(topic: str) -> str:
    """The whole text of one document. ValueError if there is no such document."""
    if topic not in document_topics():
        raise ValueError(f"There is no document '{topic}'.")
    return (KNOWLEDGE_DIR / f"{topic}.md").read_text(encoding="utf-8")


def save_document(topic: str, text: str) -> None:
    """Replace a document with the text edited on the admin page.

    The old text is copied to `DOCUMENT_HISTORY` first (e.g.
    `values-2026-12-11T14-05-00.md`), so a wrong change can be undone by hand.
    Only existing documents can be changed: no new files, no file names from
    outside the knowledge folder.
    """
    old = document_text(topic)  # also refuses unknown names
    if not text.strip():
        raise ValueError("A document cannot be empty.")
    with _write_lock:
        DOCUMENT_HISTORY.mkdir(parents=True, exist_ok=True)
        stamp = datetime.now().strftime("%Y-%m-%dT%H-%M-%S")
        (DOCUMENT_HISTORY / f"{topic}-{stamp}.md").write_text(old, encoding="utf-8")
        text = text.replace("\r\n", "\n")  # browsers send Windows line ends
        (KNOWLEDGE_DIR / f"{topic}.md").write_text(text.rstrip("\n") + "\n", encoding="utf-8")


def report_tool_use(name: str, detail: str) -> None:
    """Tell whoever is watching the graph run that a tool is being used.

    The interface uses this to highlight the tool in the diagram. Outside a
    graph run (for example in a test) there is nobody to tell, so nothing happens.
    """
    try:
        get_stream_writer()({"tool": name, "detail": detail})
    except (RuntimeError, KeyError):  # no graph run around this call
        pass


@tool
def read_document(topic: str) -> str:
    """Read one Kulturraum document, for example "accessibility" or "room_and_equipment".

    The system prompt lists the documents that exist.
    """
    report_tool_use("read_document", topic)
    # The temporary information is not a file, but the prompts name it like a
    # document, so a model may ask for it.
    if topic not in document_topics() and topic != DOCUMENT_NAME:
        return f"Error: there is no document '{topic}'. Choose from: {', '.join(document_topics())}."
    return load_info(topic)


@tool
def get_calendar(start_date: str, end_date: str, config: RunnableConfig) -> str:
    """Show the Kulturraum calendar day by day, with the weekday of each date.

    Each line is one day and says "free" or lists the events booked that day,
    each with its id. Entries marked "tentative" are held for another request
    that is still being planned; they have no id. Dates are written as
    YYYY-MM-DD. One lookup covers a limited number of days; a longer period
    answers with the limit. Days before today are "past" and can never be
    booked: a month or day named without a year means the next one.
    """
    # The docstring above is what the model reads. Errors are returned as text
    # instead of raised, so the model can correct its input and try again.
    report_tool_use("get_calendar", f"{start_date} to {end_date}")
    try:
        start, end = date.fromisoformat(start_date), date.fromisoformat(end_date)
    except ValueError:
        return "Error: dates must be written as YYYY-MM-DD, for example 2027-01-15."
    if end < start:
        return "Error: end_date is before start_date."
    max_days = get("calendar_max_days")  # a setting on the admin page
    if (end - start).days >= max_days:
        return f"Error: ask for at most {max_days} days at a time."
    # An event is always in the future. Models sometimes look up this
    # year's January in December; the days of a period that is over would
    # all look "free" and be offered to the organiser. So a past period
    # answers with the same period in the next year that is still to come.
    today = date.today()
    if end < today:
        years = today.year - end.year + (1 if end.replace(year=today.year) < today else 0)
        later_start, later_end = _years_later(start, years), _years_later(end, years)
        return (
            f"Error: {start_date} to {end_date} is over (today is {today.isoformat()}). "
            "Events are always in the future: a month or day without a year means the next one. "
            f"Look up {later_start.isoformat()} to {later_end.isoformat()} instead."
        )

    events_by_day: dict[str, list[str]] = {}
    for event in calendar_store.load_events():
        entry = f"{event['start']}-{event['end']} {event['title']} [id {event['id']}]"
        events_by_day.setdefault(event["date"], []).append(entry)
    # Dates held by other requests still in planning, without their names
    # (privacy). The asking case's own dates are left out: `config` is filled
    # in by LangGraph, its thread_id is the case. Imported here, because
    # cases.py imports this module through the graph.
    from app.planning.cases import tentative_holds

    asking = (config.get("configurable") or {}).get("thread_id")
    for hold in tentative_holds(except_case=asking):
        times = f"{hold['start']}-{hold['end']}" if hold["start"] and hold["end"] else "time open"
        events_by_day.setdefault(hold["date"], []).append(f"{times} tentative: held for another request in planning")

    lines = []
    day = start
    while day <= end:
        booked = events_by_day.get(day.isoformat())
        if day < today:  # part of the period is over: never offer those days
            lines.append(f"{day.isoformat()} {day:%A}: past, cannot be booked")
        else:
            lines.append(f"{day.isoformat()} {day:%A}: {'; '.join(booked) if booked else 'free'}")
        day += timedelta(days=1)
    return "\n".join(lines)


def _today_text() -> str:
    """Today as YYYY-MM-DD (compared as text with dates in the same form)."""
    return date.today().isoformat()


def _years_later(day: date, years: int) -> date:
    """The same day `years` later (29 February becomes 28 February)."""
    try:
        return day.replace(year=day.year + years)
    except ValueError:
        return day.replace(year=day.year + years, day=28)


@tool
def change_calendar(
    action: Literal["add", "update", "delete"],
    config: RunnableConfig,
    event_id: str | None = None,
    date: str | None = None,
    start: str | None = None,
    end: str | None = None,
    title: str | None = None,
    this_conversation: bool = False,
) -> str:
    """Add, update or delete one event in the Kulturraum calendar.

    add     needs date (YYYY-MM-DD), start and end (HH:MM) and title. Set
            this_conversation to true if the event is the one this email
            conversation is about.
    update  needs event_id, and only the fields that change.
    delete  needs event_id.
    The ids are shown by get_calendar: look the event up first.
    """
    # `config` is filled in by LangGraph and is not shown to the model. Its
    # thread_id is the id of the case, which links a new event to the case.
    report_tool_use("change_calendar", f"{action} {event_id or title or ''}")
    try:
        if action == "add":
            if not (date and start and end and title):
                return "Error: 'add' needs date, start, end and title."
        # Events are always in the future (also when moving one).
        if date and action in ("add", "update") and date < _today_text():
            return f"Error: {date} is in the past (today is {_today_text()}). Use a future date."
            case_id = config["configurable"]["thread_id"] if this_conversation else None
            event = calendar_store.add_event(date, start, end, title, case_id)
            return f"Added: {_describe(event)}"
        if not event_id:
            return f"Error: '{action}' needs the event_id. Look it up with get_calendar."
        if action == "update":
            event = calendar_store.update_event(event_id, date=date, start=start, end=end, title=title)
            return f"Updated: {_describe(event)}"
        return f"Deleted: {_describe(calendar_store.delete_event(event_id))}"
    except ValueError as error:  # returned as text, so the model can correct itself
        return f"Error: {error}"


def _describe(event: dict) -> str:
    return f"{event['date']} {event['start']}-{event['end']} {event['title']} [id {event['id']}]"


# ---------------------------------------------------------------------------
# Approval of calendar changes (human in the loop)
# ---------------------------------------------------------------------------
# `revise_draft` pauses before every `change_calendar` call until a volunteer
# approves or rejects it (HumanInTheLoopMiddleware, see nodes.py). These two
# functions say what a proposed call would do, so the volunteer can judge it.
EVENT_FIELDS = ("date", "start", "end", "title")


def calendar_change_preview(args: dict) -> dict:
    """A proposed `change_calendar` call as plain data for the interface.

        {"action": "add" | "update" | "delete",
         "event": the event as it is now (update, delete), or None,
         "changes": the new values the call sets (add, update),
         "unknown_event": True if the event_id is not in the calendar}
    """
    event = None
    if args.get("event_id"):
        found = [e for e in calendar_store.load_events() if e["id"] == args["event_id"]]
        event = {field: found[0][field] for field in EVENT_FIELDS} if found else None
    return {
        "action": args.get("action"),
        "event": event,
        "changes": {field: args[field] for field in EVENT_FIELDS if args.get(field)},
        "unknown_event": bool(args.get("event_id")) and event is None,
    }


def describe_calendar_change(tool_call: dict, state=None, runtime=None) -> str:
    """One English sentence about a proposed change (terminal and logs).

    The signature is the one HumanInTheLoopMiddleware expects for a
    `description`; only the tool call is needed here.
    """
    preview = calendar_change_preview(tool_call["args"])

    def text(values: dict) -> str:
        return " ".join(str(values[field]) for field in EVENT_FIELDS if values.get(field))

    if preview["unknown_event"]:
        return f"{preview['action']}: event {tool_call['args'].get('event_id')} (not in the calendar)"
    if preview["action"] == "add":
        return f"Add: {text(preview['changes'])}"
    if preview["action"] == "delete":
        return f"Delete: {text(preview['event'])}"
    return f"Change: {text(preview['event'])} -> {text(preview['changes'])}"
