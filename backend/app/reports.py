""""Report a problem" and "Share a suggestion": save a snapshot of the app
for review later.

A volunteer presses one of the two buttons in the header (on the main page or
the admin page) and writes a few words: what went wrong (optional for a
problem) or what could be better (required for a suggestion). `save_report`
then writes one JSON file with:

- the kind ("problem" or "suggestion"), what the volunteer wrote, the page, and what the interface showed
  (selected email, error message on screen, language);
- the selected case: what the interface shows (`case_view`) and the raw state
  the graph saved, with the next step and the pause it waits in, if any;
- the settings that differ from the defaults, the temporary information and
  today's costs.

Problems go to `REPORTS_DIR` (backend/data/reports), suggestions to
`SUGGESTIONS_DIR` (backend/data/reports/suggestions); both are ignored by git.
Nothing is sent anywhere: a developer opens the files later. They may contain
email text (personal data), like the case database itself.
"""

import json
from datetime import datetime

from app import settings, usage
from app.config import REPORTS_DIR, SUGGESTIONS_DIR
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


def save_report(kind: str, note: str, page: str, client: dict, email_id: str | None) -> str:
    """Write one report file and return its name.

    `kind` is "problem" or "suggestion": it decides the folder and the start
    of the file name. A suggestion without a note is refused (ValueError).

    `client` is what the interface sends about itself (free form). A part
    that cannot be read (e.g. a case that is just being reset) is written
    as an error instead, so a report is always saved.
    """
    if kind == "suggestion" and not note:
        raise ValueError("A suggestion needs a comment.")
    now = datetime.now()
    report = {"time": now.isoformat(timespec="seconds"), "kind": kind, "page": page, "note": note, "client": client}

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

    folder = SUGGESTIONS_DIR if kind == "suggestion" else REPORTS_DIR
    folder.mkdir(parents=True, exist_ok=True)
    name = f"{'suggestion' if kind == 'suggestion' else 'report'}-{now:%Y-%m-%dT%H-%M-%S}.json"
    # default=str: dates and other objects the graph keeps are written as text.
    (folder / name).write_text(json.dumps(report, indent=2, ensure_ascii=False, default=str), encoding="utf-8")
    return name


def count_reports() -> int:
    """How many problem reports are waiting in the folder (for the admin page)."""
    return len(list(REPORTS_DIR.glob("report-*.json"))) if REPORTS_DIR.exists() else 0


def count_suggestions() -> int:
    """How many suggestions are waiting in their folder (for the admin page)."""
    return len(list(SUGGESTIONS_DIR.glob("suggestion-*.json"))) if SUGGESTIONS_DIR.exists() else 0
