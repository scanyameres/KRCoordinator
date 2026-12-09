"""What the assistant can look up: the Kulturraum's rules and the calendar.

Both come from files in `backend/sample_data` for now (invented data). Later
the calendar becomes a real calendar connection and the rules are joined by a
search over past emails (RAG).
"""

import json
from datetime import date, timedelta

from langchain_core.tools import tool

from app.config import SAMPLE_DIR

MAX_CALENDAR_DAYS = 62  # longest period one calendar lookup may cover


def load_info() -> str:
    """Return the rules and room description as text."""
    return (SAMPLE_DIR / "kulturraum_info.md").read_text(encoding="utf-8")


def load_events() -> list[dict]:
    """Return the events already in the calendar."""
    return json.loads((SAMPLE_DIR / "fake_calendar.json").read_text(encoding="utf-8"))


@tool
def get_calendar(start_date: str, end_date: str) -> str:
    """Show the Kulturraum calendar day by day, with the weekday of each date.

    Each line is one day and says "free" or lists the events booked that day.
    Dates are written as YYYY-MM-DD. One lookup covers at most 62 days.
    """
    # The docstring above is what the model reads. Errors are returned as text
    # instead of raised, so the model can correct its input and try again.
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
