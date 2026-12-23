"""The connection to a Google calendar (used when CALENDAR_SOURCE=google).

The app signs in as a Google service account: a "robot" account with its own
email address, whose key is the file `data/google-service-account.json`. It
can only see the calendars that were shared with that email address.

This module only translates between Google's event format and ours. The rest
of the application never calls it directly: it goes through
`calendar_store.py`, which keeps the same functions for both sources.

Our event:    {"id", "date", "start", "end", "title", "description"?, "case_id"?}
Google event: {"id", "summary", "description", "start": {"dateTime"},
               "end": {"dateTime"}, "extendedProperties": {"private": {"case_id"}}}

The description (what happens, and who organises it) is only written, never
read back: the app does not need it, and a change of date or title (PATCH)
leaves it as it is in Google.

The case id is stored as a "private extended property": invisible in the
Google Calendar interface, but kept with the event and returned to the app.
"""

from datetime import date, datetime, time, timedelta
from functools import lru_cache
from urllib.parse import quote
from zoneinfo import ZoneInfo

from app.config import GOOGLE_CALENDAR_ID, GOOGLE_SERVICE_ACCOUNT_FILE

TIMEZONE = "Europe/Berlin"  # the Kulturraum is in Lindau
ZONE = ZoneInfo(TIMEZONE)
# Only this permission is asked for: reading and changing events (not the
# calendar's settings or sharing).
SCOPES = ["https://www.googleapis.com/auth/calendar.events"]
# Which events are loaded: from a year ago until two years ahead. A limit is
# needed, because a repeating event without an end date never stops.
PAST_DAYS, FUTURE_DAYS = 365, 730
TIMEOUT = 20  # seconds to wait for Google


@lru_cache
def _session():
    """A logged-in HTTP session; it renews its access token by itself."""
    # Imported here, so the app still starts without Google when CALENDAR_SOURCE=local.
    from google.auth.transport.requests import AuthorizedSession
    from google.oauth2 import service_account

    if not GOOGLE_CALENDAR_ID:
        raise RuntimeError("GOOGLE_CALENDAR_ID is not set in .env.")
    if not GOOGLE_SERVICE_ACCOUNT_FILE.exists():
        raise RuntimeError(f"The Google key file is missing: {GOOGLE_SERVICE_ACCOUNT_FILE}")
    credentials = service_account.Credentials.from_service_account_file(
        str(GOOGLE_SERVICE_ACCOUNT_FILE), scopes=SCOPES
    )
    return AuthorizedSession(credentials)


def _url(event_id: str = "") -> str:
    base = f"https://www.googleapis.com/calendar/v3/calendars/{quote(GOOGLE_CALENDAR_ID)}/events"
    return f"{base}/{quote(event_id)}" if event_id else base


def calendar_link() -> str:
    """A link that opens the calendar in Google Calendar (for the interface).
    It shows the events to anyone signed in with an account it is shared with."""
    return f"https://calendar.google.com/calendar/r?cid={quote(GOOGLE_CALENDAR_ID)}"


def _call(method: str, url: str, **kwargs) -> dict:
    """Send one request to Google; a refusal becomes a readable error."""
    response = _session().request(method, url, timeout=TIMEOUT, **kwargs)
    if response.status_code in (404, 410):  # deleted meanwhile, or a wrong id
        raise ValueError("There is no such event in the calendar (any more).")
    if not response.ok:
        try:
            message = response.json()["error"]["message"]
        except (ValueError, KeyError, TypeError):
            message = response.text[:200]
        raise RuntimeError(f"Google Calendar answered {response.status_code}: {message}")
    return response.json() if response.content else {}


# --- Translating between the two formats ----------------------------------
def _from_google(item: dict) -> dict | None:
    """One Google event in our format, or None if it cannot be shown."""
    start, end = item.get("start", {}), item.get("end", {})
    if "dateTime" in start:
        begins = datetime.fromisoformat(start["dateTime"]).astimezone(ZONE)
        ends = datetime.fromisoformat(end["dateTime"]).astimezone(ZONE)
        day, start_time, end_time = begins.date(), f"{begins:%H:%M}", f"{ends:%H:%M}"
    elif "date" in start:  # an all-day event: it blocks the whole day
        day, start_time, end_time = date.fromisoformat(start["date"]), "00:00", "23:59"
    else:
        return None
    event = {
        "id": item["id"],
        "date": day.isoformat(),
        "start": start_time,
        "end": end_time,
        "title": " ".join((item.get("summary") or "(no title)").split()),
    }
    case_id = item.get("extendedProperties", {}).get("private", {}).get("case_id")
    if case_id:
        event["case_id"] = case_id
    return event


def _to_google(event: dict) -> dict:
    """Our event (already checked by calendar_store) in Google's format."""
    day = date.fromisoformat(event["date"])
    start, end = time.fromisoformat(event["start"]), time.fromisoformat(event["end"])
    end_day = day + timedelta(days=1) if end < start else day  # runs past midnight
    body = {
        "summary": event["title"],
        "start": {"dateTime": f"{day}T{start:%H:%M}:00", "timeZone": TIMEZONE},
        "end": {"dateTime": f"{end_day}T{end:%H:%M}:00", "timeZone": TIMEZONE},
    }
    if event.get("description"):
        body["description"] = event["description"]
    if event.get("case_id"):
        body["extendedProperties"] = {"private": {"case_id": event["case_id"]}}
    return body


# --- The four operations calendar_store needs ------------------------------
def list_events() -> list[dict]:
    """All events in the loaded period, earliest first."""
    today = datetime.now(ZONE).replace(hour=0, minute=0, second=0, microsecond=0)
    params = {
        "singleEvents": "true",  # a repeating event comes as one entry per date
        "orderBy": "startTime",
        "timeMin": (today - timedelta(days=PAST_DAYS)).isoformat(),
        "timeMax": (today + timedelta(days=FUTURE_DAYS)).isoformat(),
        "maxResults": 2500,
    }
    events, page = [], None
    while True:  # Google answers in pages
        answer = _call("GET", _url(), params={**params, **({"pageToken": page} if page else {})})
        events += [e for e in map(_from_google, answer.get("items", [])) if e]
        page = answer.get("nextPageToken")
        if not page:
            return events


def insert_event(event: dict) -> dict:
    """Add an event; returns it with the id Google gave it."""
    return _from_google(_call("POST", _url(), json=_to_google(event)))


def replace_event(event: dict) -> dict:
    """Overwrite date, times, title and case of an existing event."""
    return _from_google(_call("PATCH", _url(event["id"]), json=_to_google(event)))


def remove_event(event_id: str) -> None:
    _call("DELETE", _url(event_id))
