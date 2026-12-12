"""The Kulturraum calendar: which events are booked on which day.

For now the calendar is a local file, `data/calendar.json`. The first time it
is needed, it is copied from `sample_data/sample_calendar.json`: the real
Kulturraum events from December 2026 to February 2027, taken once from its
public Google calendar (not synced).
Later this module will talk to the real calendar instead; the rest of the
application only uses the functions below.

One event is a dict:

    {"id": "a1b2c3", "date": "2027-01-13", "start": "19:00", "end": "21:30",
     "title": "Filmabend", "case_id": "fake-001"}

`case_id` is only set for an event the assistant added when it confirmed a
case; it links the calendar entry to that conversation.
"""

import json
import threading
import uuid
from datetime import date, time

from app.config import CALENDAR, SAMPLE_DIR

_lock = threading.Lock()  # the assistant and a volunteer may write at the same time


def _new_id() -> str:
    return uuid.uuid4().hex[:6]


def _read() -> list[dict]:
    if not CALENDAR.exists():  # first use: start from the sample calendar
        events = json.loads((SAMPLE_DIR / "sample_calendar.json").read_text(encoding="utf-8"))
        _write([{"id": _new_id(), **event} for event in events])
    return json.loads(CALENDAR.read_text(encoding="utf-8"))


def _write(events: list[dict]) -> None:
    CALENDAR.parent.mkdir(exist_ok=True)
    events = sorted(events, key=lambda event: (event["date"], event["start"]))
    CALENDAR.write_text(json.dumps(events, indent=2, ensure_ascii=False), encoding="utf-8")


def _clean(event: dict) -> dict:
    """Check one event and return it in the stored form. Raises ValueError."""
    title = " ".join(str(event.get("title") or "").split())
    if not title:
        raise ValueError("An event needs a title.")
    try:
        date.fromisoformat(event["date"])
        # An end before the start is allowed: the event runs past midnight.
        start, end = time.fromisoformat(event["start"]), time.fromisoformat(event["end"])
    except (KeyError, TypeError, ValueError):
        raise ValueError("An event needs a date (YYYY-MM-DD), a start and an end time (HH:MM).")
    cleaned = {
        "id": event.get("id") or _new_id(),
        "date": event["date"],
        "start": f"{start:%H:%M}",
        "end": f"{end:%H:%M}",
        "title": title,
    }
    if event.get("case_id"):
        cleaned["case_id"] = event["case_id"]
    return cleaned


def load_events() -> list[dict]:
    """Return all events in the calendar, earliest first."""
    with _lock:
        return _read()


def save_events(events: list[dict]) -> list[dict]:
    """Replace the whole calendar (used when a volunteer edits it by hand)."""
    cleaned = [_clean(event) for event in events]
    with _lock:
        _write(cleaned)
    return cleaned


def add_event(day: str, start: str, end: str, title: str, case_id: str | None = None) -> dict:
    """Add one event and return it as stored."""
    event = _clean({"date": day, "start": start, "end": end, "title": title, "case_id": case_id})
    with _lock:
        _write(_read() + [event])
    return event


def update_event(event_id: str, **changes) -> dict:
    """Change the given fields (date, start, end, title) of one event."""
    with _lock:
        events = _read()
        old = next((event for event in events if event["id"] == event_id), None)
        if old is None:
            raise ValueError(f"There is no event with the id '{event_id}'.")
        new = _clean({**old, **{key: value for key, value in changes.items() if value}})
        _write([new if event["id"] == event_id else event for event in events])
    return new


def delete_event(event_id: str) -> dict:
    """Remove one event and return it."""
    with _lock:
        events = _read()
        old = next((event for event in events if event["id"] == event_id), None)
        if old is None:
            raise ValueError(f"There is no event with the id '{event_id}'.")
        _write([event for event in events if event["id"] != event_id])
    return old


def event_of_case(case_id: str) -> dict | None:
    """The first calendar entry of a confirmed case, or None if it has none."""
    return next((event for event in load_events() if event.get("case_id") == case_id), None)


def events_of_case(case_id: str) -> list[dict]:
    """All calendar entries of a case, earliest first: one per date of the event.

    A case counts as confirmed while it has at least one entry, so cancelling
    one date of a series keeps the others and the case confirmed.
    """
    return [event for event in load_events() if event.get("case_id") == case_id]


def forget_case_events(case_id: str) -> None:
    """Remove the entries of one case (when the case starts over)."""
    with _lock:
        _write([event for event in _read() if event.get("case_id") != case_id])
