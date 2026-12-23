"""The Kulturraum calendar: which events are booked on which day.

The calendar is in one of two places, chosen with CALENDAR_SOURCE in `.env`:

- "local": the file `data/calendar.json`. The first time it is needed, it is
  copied from `sample_data/sample_calendar.json` (real Kulturraum events from
  December 2026 to February 2027, taken once from its public calendar).
- "google": a Google calendar, through `app/google_calendar.py`.

The rest of the application only uses the public functions below, which work
the same way for both. Underneath they need four operations from the source:
list all events, insert one, replace one, remove one.

One event is a dict:

    {"id": "a1b2c3", "date": "2027-01-13", "start": "19:00", "end": "21:30",
     "title": "Filmabend", "case_id": "fake-001", "description": "..."}

`case_id` and `description` are only set for an event the assistant added
when it confirmed a case: the id links the calendar entry to that
conversation, the description says what happens and who organises it.
"""

import json
import threading
import time as clock
import uuid
from datetime import date, time

from app.config import CALENDAR, CALENDAR_SOURCE, GOOGLE_CALENDAR_ID, SAMPLE_DIR

USE_GOOGLE = CALENDAR_SOURCE == "google"
if USE_GOOGLE:
    from app import google_calendar

_lock = threading.Lock()  # the assistant and a volunteer may write at the same time

# Google answers in a fraction of a second, but one page of the interface can
# ask for the calendar many times (once per case). So the events are kept for
# a few seconds. Our own changes empty this cache at once; changes made
# directly in Google Calendar show up after at most CACHE_SECONDS.
CACHE_SECONDS = 30
_cache: dict = {"events": None, "time": 0.0}


def calendar_link() -> str | None:
    """A link to open the calendar (Google only; None for the local file)."""
    return google_calendar.calendar_link() if USE_GOOGLE else None


def describe_source() -> str:
    """Where the calendar is, in words (for the admin page)."""
    return f"Google calendar {GOOGLE_CALENDAR_ID}" if USE_GOOGLE else "the local file"


# --- The four operations, for each source ----------------------------------
def _new_id() -> str:
    return uuid.uuid4().hex[:6]


def _read_file() -> list[dict]:
    if not CALENDAR.exists():  # first use: start from the sample calendar
        events = json.loads((SAMPLE_DIR / "sample_calendar.json").read_text(encoding="utf-8"))
        _write_file([{"id": _new_id(), **event} for event in events])
    return json.loads(CALENDAR.read_text(encoding="utf-8"))


def _write_file(events: list[dict]) -> None:
    CALENDAR.parent.mkdir(exist_ok=True)
    events = sorted(events, key=lambda event: (event["date"], event["start"]))
    CALENDAR.write_text(json.dumps(events, indent=2, ensure_ascii=False), encoding="utf-8")


def _list() -> list[dict]:
    if not USE_GOOGLE:
        return _read_file()
    if _cache["events"] is None or clock.monotonic() - _cache["time"] > CACHE_SECONDS:
        _cache.update(events=google_calendar.list_events(), time=clock.monotonic())
    return [dict(event) for event in _cache["events"]]  # copies: callers may change them


def _insert(event: dict) -> dict:
    if USE_GOOGLE:
        _cache["events"] = None
        return google_calendar.insert_event(event)
    event = {**event, "id": _new_id()}
    _write_file(_read_file() + [event])
    return event


def _replace(event: dict) -> dict:
    if USE_GOOGLE:
        _cache["events"] = None
        return google_calendar.replace_event(event)
    _write_file([event if old["id"] == event["id"] else old for old in _read_file()])
    return event


def _remove(event_id: str) -> None:
    if USE_GOOGLE:
        _cache["events"] = None
        google_calendar.remove_event(event_id)
        return
    _write_file([event for event in _read_file() if event["id"] != event_id])


# --- Checking an event ------------------------------------------------------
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
        "id": event.get("id") or "",  # empty for a new event: the source gives it one
        "date": event["date"],
        "start": f"{start:%H:%M}",
        "end": f"{end:%H:%M}",
        "title": title,
    }
    if event.get("case_id"):
        cleaned["case_id"] = event["case_id"]
    if event.get("description"):
        cleaned["description"] = str(event["description"]).strip()
    return cleaned


def _find(events: list[dict], event_id: str) -> dict:
    old = next((event for event in events if event["id"] == event_id), None)
    if old is None:
        raise ValueError(f"There is no event with the id '{event_id}'.")
    return old


# --- What the rest of the application uses ---------------------------------
def load_events() -> list[dict]:
    """Return all events in the calendar, earliest first."""
    with _lock:
        return sorted(_list(), key=lambda event: (event["date"], event["start"]))


def save_events(events: list[dict]) -> list[dict]:
    """Replace the whole calendar with the list a volunteer edited by hand.

    Only the differences are sent: events no longer in the list are removed,
    changed ones replaced, new ones (without a known id) added.
    """
    cleaned = [_clean(event) for event in events]  # all checked before any change
    with _lock:
        if not USE_GOOGLE:  # one write of the whole file
            _write_file([{**event, "id": event["id"] or _new_id()} for event in cleaned])
            return _read_file()
        current = {event["id"]: event for event in _list()}
        kept = {event["id"] for event in cleaned if event["id"] in current}
        for event_id in current.keys() - kept:
            _remove(event_id)
        for event in cleaned:
            if event["id"] not in current:
                _insert(event)
            elif event != current[event["id"]]:
                _replace(event)
        return _list()


def add_event(
    day: str, start: str, end: str, title: str, case_id: str | None = None, description: str = ""
) -> dict:
    """Add one event and return it as stored."""
    event = _clean(
        {"date": day, "start": start, "end": end, "title": title, "case_id": case_id, "description": description}
    )
    with _lock:
        return _insert(event)


def update_event(event_id: str, **changes) -> dict:
    """Change the given fields (date, start, end, title) of one event."""
    with _lock:
        old = _find(_list(), event_id)
        new = _clean({**old, **{key: value for key, value in changes.items() if value}})
        return _replace(new)


def delete_event(event_id: str) -> dict:
    """Remove one event and return it."""
    with _lock:
        old = _find(_list(), event_id)
        _remove(event_id)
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
        for event in _list():
            if event.get("case_id") == case_id:
                _remove(event["id"])
