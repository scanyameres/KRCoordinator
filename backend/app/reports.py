""""Report a problem": save a snapshot of the app for review later.

A volunteer presses "Report a problem" (on the main page or the admin page)
and may say in a few words what went wrong. `save_report` then writes one JSON
file to `REPORTS_DIR` (backend/data/reports, ignored by git) with:

- what the volunteer wrote, the page, and what the interface showed
  (selected email, error message on screen, language);
- the selected case: what the interface shows (`case_view`) and the raw state
  the graph saved, with the next step and the pause it waits in, if any;
- the settings that differ from the defaults, the temporary information and
  today's costs.

Nothing is sent anywhere: a developer opens the files later. They may contain
email text (personal data), like the case database itself.
"""

import json
from datetime import datetime

from app import settings, usage
from app.config import REPORTS_DIR
from app.planning import cases
from app.planning.knowledge import list_temporary


def _case_snapshot(email_id: str) -> dict:
    """The case of the selected email, as shown and as saved by the graph."""
    case_id = cases.case_for_email(email_id)
    snapshot = cases.get_graph().get_state(cases.config_for(case_id))
    return {
        "case_id": case_id,
        "view": cases.case_view(case_id),
        "state": snapshot.values,
        "next": list(snapshot.next),  # the node(s) that would run next
        "waiting_for": [task.interrupts for task in snapshot.tasks if task.interrupts],
        "saved_at": snapshot.created_at,
    }


def save_report(note: str, page: str, client: dict, email_id: str | None) -> str:
    """Write one report file and return its name.

    `client` is what the interface sends about itself (free form). A part
    that cannot be read (e.g. a case that is just being reset) is written
    as an error instead, so a report is always saved.
    """
    now = datetime.now()
    report = {"time": now.isoformat(timespec="seconds"), "page": page, "note": note, "client": client}

    def add(key, read):
        try:
            report[key] = read()
        except Exception as error:  # the report must not fail because of the problem it reports
            report[key] = {"error": repr(error)}

    if email_id:
        add("case", lambda: _case_snapshot(email_id))
    add("changed_settings", lambda: {s["name"]: s["value"] for s in settings.all_settings() if s["value"] != s["default"]})
    add("temporary_information", list_temporary)
    add("usage_today", lambda: usage.summary()["today"])

    REPORTS_DIR.mkdir(parents=True, exist_ok=True)
    name = f"report-{now:%Y-%m-%dT%H-%M-%S}.json"
    # default=str: dates and other objects the graph keeps are written as text.
    (REPORTS_DIR / name).write_text(json.dumps(report, indent=2, ensure_ascii=False, default=str), encoding="utf-8")
    return name


def count_reports() -> int:
    """How many reports are waiting in the folder (for the admin page)."""
    return len(list(REPORTS_DIR.glob("report-*.json"))) if REPORTS_DIR.exists() else 0
