"""What the assistant can look up: the Kulturraum's documents and the calendar.

The documents are the real Kulturraum documents, one Markdown file per topic in
`backend/knowledge` (personal phone numbers left out). Two of them
grow while the app is used: `learned_information.md` (lasting facts) and
`temporary_information.md` (facts with an end date). Volunteers add to them
through the review, with `add_learned_entry`.
The calendar itself is kept in `app/calendar_store.py`; here are the two
tools through which a model reaches it: `get_calendar` (read) and
`change_calendar` (write, only on a volunteer's word). Later the documents are
joined by a search over past emails (RAG).
"""

import re
import threading
from datetime import date, timedelta
from typing import Literal

from langchain_core.runnables import RunnableConfig
from langchain_core.tools import tool
from langgraph.config import get_stream_writer

from app import calendar_store
from app.config import KNOWLEDGE_DIR
from app.settings import get

LEARNED_FILE = KNOWLEDGE_DIR / "learned_information.md"
TEMPORARY_FILE = KNOWLEDGE_DIR / "temporary_information.md"

# One temporary entry is one line:  - **until 2026-12-13 · staff · added 2026-12-09:** fact
TEMPORARY_LINE = re.compile(r"^- \*\*until (\d{4}-\d{2}-\d{2}) · (\w+) · added (\d{4}-\d{2}-\d{2}):\*\* (.*)$")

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


def _expired(line: str) -> bool:
    """True for a temporary entry whose last day is before today."""
    match = TEMPORARY_LINE.match(line)
    return bool(match) and date.fromisoformat(match.group(1)) < date.today()


def list_temporary() -> list[dict]:
    """Return the temporary entries, newest end date first, for the interface."""
    entries = []
    for line in TEMPORARY_FILE.read_text(encoding="utf-8").splitlines():
        if match := TEMPORARY_LINE.match(line):
            until, source, added, fact = match.groups()
            entries.append(
                {"until": until, "source": source, "added": added, "fact": fact, "expired": _expired(line)}
            )
    return sorted(entries, key=lambda entry: entry["until"], reverse=True)


def add_learned_entry(topic: str, fact: str, until: str | None = None, source: str = "staff") -> None:
    """Store a fact a volunteer confirmed.

    With `until` (YYYY-MM-DD) it goes to the temporary file and is ignored
    after that day. Without it, it goes to `learned_information.md` under the
    heading `topic`; the heading is added at the end if it does not exist.
    """
    today = date.today().isoformat()
    fact = " ".join(fact.split())  # one line, no stray line breaks
    with _write_lock:
        if until:
            date.fromisoformat(until)  # refuse anything that is not a date
            with TEMPORARY_FILE.open("a", encoding="utf-8") as file:
                file.write(f"- **until {until} · {source} · added {today}:** {fact}\n")
            return

        bullet = f"- **{today} · {source}:** {fact}"
        lines = LEARNED_FILE.read_text(encoding="utf-8").rstrip("\n").splitlines()
        heading = next(
            (i for i, line in enumerate(lines) if line.lower() == f"## {topic}".lower()), None
        )
        if heading is None:
            lines += ["", f"## {topic}", "", bullet]
        else:
            # The section ends before the next heading, or at the end of the file.
            end = next(
                (i for i in range(heading + 1, len(lines)) if lines[i].startswith("## ")), len(lines)
            )
            while end > heading + 1 and not lines[end - 1].strip():
                end -= 1  # insert right after the last entry, not after blank lines
            lines.insert(end, bullet)
        LEARNED_FILE.write_text("\n".join(lines) + "\n", encoding="utf-8")


def learned_topics() -> list[str]:
    """The headings of `learned_information.md`, so the model can pick one."""
    return [
        line[3:].strip()
        for line in LEARNED_FILE.read_text(encoding="utf-8").splitlines()
        if line.startswith("## ")
    ]


def save_temporary(entries: list[dict]) -> None:
    """Replace all temporary entries (used when a volunteer edits the list).

    Each entry needs `fact` and `until` (YYYY-MM-DD). `source` and `added` are
    kept if given; a new entry gets "staff" and today. The explanation at the
    top of the file stays as it is.
    """
    today = date.today().isoformat()
    lines = []
    for entry in entries:
        fact = " ".join(entry["fact"].split())  # one line, no stray line breaks
        date.fromisoformat(entry["until"])  # refuse anything that is not a date
        source, added = entry.get("source") or "staff", entry.get("added") or today
        lines.append(f"- **until {entry['until']} · {source} · added {added}:** {fact}")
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
    except RuntimeError:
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
def get_calendar(start_date: str, end_date: str) -> str:
    """Show the Kulturraum calendar day by day, with the weekday of each date.

    Each line is one day and says "free" or lists the events booked that day,
    each with its id. Dates are written as YYYY-MM-DD. One lookup covers a
    limited number of days; a longer period answers with the limit.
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
