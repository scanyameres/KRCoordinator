"""What the assistant can look up: the Kulturraum's documents and the calendar.

The documents are the real Kulturraum documents, one Markdown file per topic in
`backend/knowledge` (personal phone numbers left out). They are changed on
purpose only: in the repository, or on the admin page (`save_document`, after
two warnings, with a copy of the old text). The one file the assistant writes
to itself is `temporary_information.md`, the staff's notes. Every fact a volunteer keeps
during a review goes there (`add_staff_fact`), with or without an end date,
and the staff remove it again in the interface. Nothing typed in the
interface changes the documents themselves, so a wrong fact stays visible in
one short list instead of hiding in a document. A fact meant to last is
written into the documents by hand, then removed from the list.
The calendar itself is kept in `app/calendar_store.py`; here are the two
tools through which a model reaches it: `get_calendar` (read) and
`change_calendar` (write, only on a volunteer's word). The search over past
emails (RAG) is in `past_emails.py`.
"""

import re
import threading
from datetime import date, datetime, timedelta
from typing import Literal

from langchain_core.runnables import RunnableConfig
from langchain_core.tools import tool
from langgraph.config import get_stream_writer

from app import calendar_store
from app.config import DOCUMENT_HISTORY, KNOWLEDGE_DIR
from app.settings import get

TEMPORARY_FILE = KNOWLEDGE_DIR / "temporary_information.md"

# One entry is one line, the end date is optional:
#   - **until 2026-12-13 · staff · added 2026-12-09:** fact
#   - **staff · added 2026-12-09:** fact            (valid until removed)
TEMPORARY_LINE = re.compile(
    r"^- \*\*(?:until (\d{4}-\d{2}-\d{2}) · )?(\w+) · added (\d{4}-\d{2}-\d{2}):\*\* (.*)$"
)

_write_lock = threading.Lock()  # two cases may add an entry at the same time


def load_info(*topics: str) -> str:
    """Return the given Kulturraum documents as one text.

    A topic is the name of a file in `backend/knowledge` without `.md`,
    for example "values". Each document is wrapped in a tag with its name, so
    the model can tell the documents apart and name its source. Temporary
    entries whose end date has passed are left out.
    """
    parts = []
    for topic in topics:
        text = (KNOWLEDGE_DIR / f"{topic}.md").read_text(encoding="utf-8")
        if topic == TEMPORARY_FILE.stem:
            text = "\n".join(line for line in text.splitlines() if not _expired(line))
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


def _expired(line: str) -> bool:
    """True for an entry whose end date is before today (never without one)."""
    match = TEMPORARY_LINE.match(line)
    return bool(match and match.group(1)) and date.fromisoformat(match.group(1)) < date.today()


def _entry_line(fact: str, until: str | None, source: str, added: str) -> str:
    """One entry as its line in the file. `until` is checked to be a date."""
    fact = " ".join(fact.split())  # one line, no stray line breaks
    if not until:
        return f"- **{source} · added {added}:** {fact}"
    date.fromisoformat(until)  # refuse anything that is not a date
    return f"- **until {until} · {source} · added {added}:** {fact}"


def list_temporary() -> list[dict]:
    """Return the entries for the interface: those without an end date first
    (they stay until someone removes them), then the latest end date first."""
    entries = []
    for line in TEMPORARY_FILE.read_text(encoding="utf-8").splitlines():
        if match := TEMPORARY_LINE.match(line):
            until, source, added, fact = match.groups()
            entries.append(
                {"until": until, "source": source, "added": added, "fact": fact, "expired": _expired(line)}
            )
    return sorted(entries, key=lambda entry: entry["until"] or "9999-12-31", reverse=True)


def add_staff_fact(fact: str, until: str | None = None, source: str = "staff") -> None:
    """Add a fact a volunteer kept during a review to `temporary_information.md`.

    With `until` (YYYY-MM-DD) the assistant ignores it after that day; without
    it, it is used until a volunteer removes it.
    """
    line = _entry_line(fact, until, source, date.today().isoformat())
    with _write_lock:
        with TEMPORARY_FILE.open("a", encoding="utf-8") as file:
            file.write(line + "\n")


def save_temporary(entries: list[dict]) -> None:
    """Replace all temporary entries (used when a volunteer edits the list).

    Each entry needs `fact`; `until` (YYYY-MM-DD) is optional. `source` and
    `added` are kept if given; a new entry gets "staff" and today. The
    explanation at the top of the file stays as it is.
    """
    today = date.today().isoformat()
    lines = [
        _entry_line(entry["fact"], entry.get("until"), entry.get("source") or "staff", entry.get("added") or today)
        for entry in entries
    ]
    with _write_lock:
        old = TEMPORARY_FILE.read_text(encoding="utf-8").rstrip("\n").splitlines()
        kept = [line for line in old if not TEMPORARY_LINE.match(line)]
        TEMPORARY_FILE.write_text("\n".join(kept + lines) + "\n", encoding="utf-8")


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
    if topic not in document_topics():
        return f"Error: there is no document '{topic}'. Choose from: {', '.join(document_topics())}."
    return load_info(topic)


@tool
def get_calendar(start_date: str, end_date: str, config: RunnableConfig) -> str:
    """Show the Kulturraum calendar day by day, with the weekday of each date.

    Each line is one day and says "free" or lists the events booked that day,
    each with its id. Entries marked "tentative" are held for another request
    that is still being planned; they have no id. Dates are written as
    YYYY-MM-DD. One lookup covers a limited number of days; a longer period
    answers with the limit.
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
        lines.append(f"{day.isoformat()} {day:%A}: {'; '.join(booked) if booked else 'free'}")
        day += timedelta(days=1)
    return "\n".join(lines)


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
