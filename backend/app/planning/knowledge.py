"""What the assistant can look up: the Kulturraum's documents and the calendar.

The documents are the real Kulturraum documents, one Markdown file per topic in
`backend/knowledge` (names of people replaced by placeholders).
The calendar is still an invented file. Later the calendar becomes a real
calendar connection and the documents are joined by a search over past emails
(RAG).
"""

import json
from datetime import date, timedelta

from langchain_core.tools import tool
from langgraph.config import get_stream_writer

from app.config import KNOWLEDGE_DIR, SAMPLE_DIR

MAX_CALENDAR_DAYS = 62  # longest period one calendar lookup may cover


def load_info(*topics: str) -> str:
    """Return the given Kulturraum documents as one text.

    A topic is the name of a file in `backend/knowledge` without `.md`,
    for example "values". Each document is wrapped in a tag with its name, so
    the model can tell the documents apart and name its source.
    """
    parts = []
    for topic in topics:
        text = (KNOWLEDGE_DIR / f"{topic}.md").read_text(encoding="utf-8")
        parts.append(f'<document name="{topic}">\n{text}\n</document>')
    return "\n\n".join(parts)


def load_events() -> list[dict]:
    """Return the events already in the calendar."""
    return json.loads((SAMPLE_DIR / "fake_calendar.json").read_text(encoding="utf-8"))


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
def get_calendar(start_date: str, end_date: str) -> str:
    """Show the Kulturraum calendar day by day, with the weekday of each date.

    Each line is one day and says "free" or lists the events booked that day.
    Dates are written as YYYY-MM-DD. One lookup covers at most 62 days.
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
    if (end - start).days >= MAX_CALENDAR_DAYS:
        return f"Error: ask for at most {MAX_CALENDAR_DAYS} days at a time."

    events_by_day: dict[str, list[str]] = {}
    for event in load_events():
        entry = f"{event['start']}-{event['end']} {event['title']}"
        events_by_day.setdefault(event["date"], []).append(entry)

    lines = []
    day = start
    while day <= end:
        booked = events_by_day.get(day.isoformat())
        lines.append(f"{day.isoformat()} {day:%A}: {'; '.join(booked) if booked else 'free'}")
        day += timedelta(days=1)
    return "\n".join(lines)
