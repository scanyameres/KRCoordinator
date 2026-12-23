"""Read-only details about the backend, for the admin page.

Two things, both sent by `GET /api/system`:

- `NODES`: for every node of the graph, what it is (a model call, an agent,
  plain code, a pause), which settings and prompts it uses, which Kulturraum
  documents are put into its prompt and which tools it may call. The admin
  page shows this when a node of the diagram is clicked.
- `system_status()`: is the OpenRouter key set, which models are in use, and
  where the data is stored, with how much is in it.

Nothing here can be changed; the settings themselves are in `app/settings.py`.
Keep `NODES` in step with `planning/nodes.py` when a node starts using another
prompt or setting.
"""

import json
import sqlite3

from app import reports, settings
from app.calendar_store import USE_GOOGLE, describe_source, load_events
from app.config import (
    CALENDAR,
    CASES_DB,
    MEMORY_DB,
    EMAIL_LINKS,
    INBOX_CACHE,
    KNOWLEDGE_DIR,
    OPENROUTER_API_KEY,
    PAST_EMAILS_INDEX,
    REPO_ROOT,
    REPORTS_DIR,
    SENT_EMAILS,
    SETTINGS_FILE,
    USAGE_FILE,
)
from app.emails import load_emails, load_sent_emails
from app.planning.knowledge import document_topics
from app.planning.memory import list_facts
from app.planning.past_emails import index_size
from app.settings import (
    CALENDAR_DOCS,
    GENERAL_DOCS,
    INFRASTRUCTURE_DOCS,
    PAST_EMAILS_DOCS,
    REVIEW_DOCS,
    VALUES_DOCS,
)

# Every node that calls a model is tried `retry_attempts` times; those that
# write to the calendar or the knowledge files are not (see graph.py).
_MODEL = ["agent_model", "retry_attempts"]
_DRAFT = [*_MODEL, "draft_system", "guard"]
_CHECK = [*_MODEL, "check_intro", "guard"]

# {node: {kind, settings, documents, tools}}. kind is one of: model (one model
# call), agent (a model that calls tools in a loop), code (plain Python), pause
# (waits for a volunteer). The order of `settings` is the order on the page.
NODES = {
    "classify_email": {
        "kind": "model",
        "settings": ["triage_model", "retry_attempts", "triage_system", "triage_confirmed", "triage_cancelled"],
    },
    "auto_response": {"kind": "model", "settings": [*_DRAFT, "auto_response_task"]},
    "answer_general_request": {
        "kind": "agent",
        "settings": [
            *_MODEL, "agent_step_limit", "calendar_max_days", "confidence_threshold",
            "embedding_model", "past_email_threads",
            "general_system", "follow_up", "cancel_note", "draft_system", "guard",
        ],
        "documents": list(GENERAL_DOCS),
        "tools": ["read_document", "get_calendar", "search_past_emails"],
    },
    "extract_event_details": {"kind": "model", "settings": [*_MODEL, "extract_system", "extract_change", "guard"]},
    "check_values": {"kind": "model", "settings": [*_CHECK, "values_task"], "documents": list(VALUES_DOCS)},
    "check_calendar": {
        "kind": "agent",
        "settings": [*_CHECK, "agent_step_limit", "calendar_max_days", "calendar_task", "change_note"],
        "documents": list(CALENDAR_DOCS),
        "tools": ["get_calendar"],
    },
    "check_infrastructure": {
        "kind": "model",
        "settings": [*_CHECK, "infrastructure_task"],
        "documents": list(INFRASTRUCTURE_DOCS),
    },
    "check_past_emails": {
        "kind": "agent",
        "settings": [
            *_CHECK, "agent_step_limit", "embedding_model", "past_email_similarity",
            "past_email_threads", "past_emails_task",
        ],
        "documents": list(PAST_EMAILS_DOCS),
        "tools": ["search_past_emails"],
    },
    "decide": {"kind": "code", "settings": ["confidence_threshold"]},
    "draft_confirmation": {"kind": "model", "settings": [*_DRAFT, "confirm_task", "confirm_change_task", "change_note", "conflicts_note", "earlier_reply_note"]},
    "draft_questions": {"kind": "model", "settings": [*_DRAFT, "ask_back_task", "change_note", "conflicts_note", "earlier_reply_note"]},
    "draft_decline": {"kind": "model", "settings": [*_DRAFT, "decline_task", "change_note", "conflicts_note", "earlier_reply_note"]},
    "human_review": {"kind": "pause", "settings": []},
    "check_reviewer_input": {
        "kind": "model",
        "settings": [*_MODEL, "review_input_system", "guard"],
        "documents": list(REVIEW_DOCS),
    },
    "review_knowledge": {"kind": "pause", "settings": []},
    "revise_draft": {
        "kind": "agent",
        "settings": [
            "agent_model", "agent_step_limit", "calendar_max_days", "revise_system", "draft_system",
            "guard", "change_note", "conflicts_note", "earlier_reply_note",
        ],
        "tools": ["get_calendar", "change_calendar"],
    },
    "send_reply": {"kind": "code", "settings": []},
    "add_to_calendar": {"kind": "code", "settings": []},
}

# Every name in NODES must be a real setting: a typo fails at start-up, not on the page.
assert all(name in settings.SETTINGS for node in NODES.values() for name in node["settings"])


def _count_cases() -> int:
    """How many cases the graph has saved (one thread per case)."""
    if not CASES_DB.exists():
        return 0
    # Read-only, so this can never lock or change the case database.
    with sqlite3.connect(f"file:{CASES_DB.as_posix()}?mode=ro", uri=True) as db:
        return db.execute("SELECT COUNT(DISTINCT thread_id) FROM checkpoints").fetchone()[0]


def _entries(path) -> int:
    """How many entries a JSON file holds (0 if it does not exist yet)."""
    if not path.exists():
        return 0
    return len(json.loads(path.read_text(encoding="utf-8")))


def _file(label: str, path, amount: str) -> dict:
    """One row of the storage table: what it is, where it is, how much is in it."""
    return {"label": label, "path": path.relative_to(REPO_ROOT).as_posix(), "exists": path.exists(), "amount": amount}


def _calendar_row() -> dict:
    """The storage row of the calendar: a local file, or the Google calendar."""
    try:
        amount = f"{len(load_events())} events"
    except Exception as error:  # e.g. Google cannot be reached: show it, do not fail
        amount = f"not reachable: {error}"
    if not USE_GOOGLE:
        return _file("Calendar", CALENDAR, amount)
    return {"label": "Calendar (Google)", "path": describe_source(), "exists": True, "amount": amount}


def system_status() -> dict:
    """The current state of the backend, for the admin page."""
    return {
        "openrouter_key_set": bool(OPENROUTER_API_KEY),
        "models": {
            "triage": settings.get("triage_model"),
            "agent": settings.get("agent_model"),
            "embedding": settings.get("embedding_model"),
        },
        "storage": [
            _file("Cases (graph state)", CASES_DB, f"{_count_cases()} cases"),
            _calendar_row(),
            _file("Emails copied from the mailbox", INBOX_CACHE, f"{_entries(INBOX_CACHE)} emails"),
            _file("Sent replies (simulated)", SENT_EMAILS, f"{len(load_sent_emails())} replies"),
            _file("Emails added to a case", EMAIL_LINKS, f"{_entries(EMAIL_LINKS)} emails"),
            _file(
                "Search index of past emails",
                PAST_EMAILS_INDEX,
                "{} emails from {} conversations".format(*index_size()),
            ),
            _file("Changed settings", SETTINGS_FILE, f"{_entries(SETTINGS_FILE)} changed"),
            _file("Token usage and cost per day", USAGE_FILE, f"{_entries(USAGE_FILE)} days"),
            _file("Kulturraum documents", KNOWLEDGE_DIR, f"{len(document_topics())} documents"),
            _file("Temporary information (long-term memory)", MEMORY_DB, f"{len(list_facts())} facts"),
            _file(
                "Problem reports and suggestions",
                REPORTS_DIR,
                f"{reports.count_reports()} reports, {reports.count_suggestions()} suggestions",
            ),
        ],
        "emails_in_inbox": len(load_emails()),
    }
