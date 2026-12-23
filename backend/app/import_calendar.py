"""Copy the events of the local calendar into the Google calendar (one-off).

Run from the `backend` folder:

    uv run python -m app.import_calendar          # shows what it would copy
    uv run python -m app.import_calendar --apply  # copies it

It reads `data/calendar.json` (or the sample calendar, if that file does not
exist yet) and adds every event to the calendar GOOGLE_CALENDAR_ID, with its
case link. An event that is already there (same date, times and title) is
skipped, so running it twice does not create doubles. Nothing is deleted.
"""

import json
import sys
import time

from app import google_calendar
from app.config import CALENDAR, GOOGLE_CALENDAR_ID, SAMPLE_DIR


def _key(event: dict) -> tuple:
    return event["date"], event["start"], event["end"], event["title"]


def main(apply: bool) -> None:
    source = CALENDAR if CALENDAR.exists() else SAMPLE_DIR / "sample_calendar.json"
    local = json.loads(source.read_text(encoding="utf-8"))
    present = {_key(event) for event in google_calendar.list_events()}  # also checks access
    missing = [event for event in local if _key(event) not in present]
    print(f"{len(local)} events in {source.name}, {len(local) - len(missing)} already in {GOOGLE_CALENDAR_ID}.")

    if not apply:
        for event in missing:
            print(f"  would add: {event['date']} {event['start']}-{event['end']} {event['title']}")
        print(f"{len(missing)} to add. Run again with --apply to copy them.")
        return
    for number, event in enumerate(missing, 1):
        google_calendar.insert_event(event)
        print(f"  {number}/{len(missing)} added: {event['date']} {event['title']}")
        time.sleep(0.2)  # stay well below Google's limit of requests per second
    print("Done.")


if __name__ == "__main__":
    main(apply="--apply" in sys.argv)
