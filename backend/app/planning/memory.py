"""Long-term memory: the staff's temporary facts, in a LangGraph `SqliteStore`.

Short-term memory is the state of one case, saved by the checkpointer under
the case's thread_id (`graph.py`). Long-term memory is shared by all cases:
what a volunteer told the assistant once ("this week only 10 chairs") must
hold for every other case too. LangGraph keeps such data in a *store*: a
key-value database where each item lives in a *namespace* (like a folder).

    namespace   ("kulturraum", "temporary_facts")
    key         a random id per fact
    value       {"fact": "...", "until": "YYYY-MM-DD" or None,
                 "source": "staff", "added": "YYYY-MM-DD"}

The store is one SQLite file (`MEMORY_DB`), next to the case database. It is
attached to the graph (`builder.compile(store=...)` in `graph.py`), so any
node could reach it with `get_store()`; the nodes use the helpers below,
which work on the same store. The API uses them too, for the list on the
left of the interface.

A fact enters the store in two ways: a volunteer keeps it during a review
(`review_knowledge` -> `add_fact`), or edits the list in the interface
(`save_facts`). A fact with an end date is ignored by the assistant after
that day (`facts_document` leaves it out); one without stays until removed.
"""

import sqlite3
import uuid
from datetime import date
from functools import lru_cache

from langgraph.store.base import PutOp
from langgraph.store.sqlite import SqliteStore

from app.config import MEMORY_DB

NAMESPACE = ("kulturraum", "temporary_facts")

# The name under which the facts appear in the prompts, like a document
# (`load_info("temporary_information")`, `LEARNED_DOCS` in settings.py).
DOCUMENT_NAME = "temporary_information"

# The text above the facts in the prompt. It tells the model what they are
# and that they take priority over the documents.
DOCUMENT_INTRO = """# Temporary information

What volunteers told the assistant during the review of drafts, and kept.
Some facts are true only for a limited time, for example "this week there are
only 10 chairs"; others have no known end. They take priority over the official
documents and over `learned_information`. Facts whose end date has passed are
not listed.

## Entries
"""


@lru_cache  # one store (and one database connection) for the whole program
def get_store() -> SqliteStore:
    """The store, opened once. The file and its table are created on first use."""
    MEMORY_DB.parent.mkdir(exist_ok=True)
    # check_same_thread=False: cases run in background threads, the API in
    # others. The store has its own lock around every database access.
    # isolation_level=None: the store opens and commits its transactions itself.
    conn = sqlite3.connect(MEMORY_DB, check_same_thread=False, isolation_level=None)
    store = SqliteStore(conn)
    store.setup()
    return store


def _expired(until: str | None) -> bool:
    """True for a fact whose end date is before today (never without one)."""
    return bool(until) and date.fromisoformat(until) < date.today()


def _value(fact: str, until: str | None, source: str, added: str) -> dict:
    """One fact as it is stored. `until` must be a date (ValueError otherwise)."""
    fact = " ".join(fact.split())  # one line, no stray line breaks
    if not fact:
        raise ValueError("A fact cannot be empty.")
    if until:
        date.fromisoformat(until)  # refuse anything that is not a date
    return {"fact": fact, "until": until or None, "source": source, "added": added}


def list_facts() -> list[dict]:
    """All facts for the interface: those without an end date first (they stay
    until someone removes them), then the latest end date first."""
    items = get_store().search(NAMESPACE, limit=10_000)  # the default limit is 10
    facts = [{**item.value, "expired": _expired(item.value["until"])} for item in items]
    # Oldest first, then sorted by end date (stable sort keeps that order).
    facts.sort(key=lambda fact: fact["added"])
    return sorted(facts, key=lambda fact: fact["until"] or "9999-12-31", reverse=True)


def add_fact(fact: str, until: str | None = None, source: str = "staff") -> None:
    """Store one fact a volunteer kept during a review.

    With `until` (YYYY-MM-DD) the assistant ignores it after that day; without
    it, it is used until a volunteer removes it.
    """
    value = _value(fact, until, source, date.today().isoformat())
    get_store().put(NAMESPACE, uuid.uuid4().hex, value)


def save_facts(entries: list[dict]) -> None:
    """Replace all facts with the list edited in the interface.

    Each entry needs `fact`; `until` (YYYY-MM-DD) is optional. `source` and
    `added` are kept if given; a new entry gets "staff" and today. All
    entries are checked before anything is changed, and the change is made
    in one batch, so a wrong entry leaves the old list as it was.
    """
    today = date.today().isoformat()
    new = [
        _value(entry["fact"], entry.get("until"), entry.get("source") or "staff", entry.get("added") or today)
        for entry in entries
    ]
    store = get_store()
    old_keys = [item.key for item in store.search(NAMESPACE, limit=10_000)]
    # A PutOp with value None deletes the item.
    operations = [PutOp(NAMESPACE, key, None) for key in old_keys]
    operations += [PutOp(NAMESPACE, uuid.uuid4().hex, value) for value in new]
    store.batch(operations)


def facts_document() -> str:
    """The facts as one text for the prompts, without the expired ones.

    Same line format as before the store was used, e.g.
    `- **until 2026-12-13 · staff · added 2026-12-09:** fact`.
    """
    lines = []
    for fact in list_facts():
        if fact["expired"]:
            continue
        until = f"until {fact['until']} · " if fact["until"] else ""
        lines.append(f"- **{until}{fact['source']} · added {fact['added']}:** {fact['fact']}")
    return DOCUMENT_INTRO + "\n" + ("\n".join(lines) or "(none at the moment)")
