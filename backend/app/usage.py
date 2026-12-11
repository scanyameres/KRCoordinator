"""Token usage and cost per day, who caused them, and the daily cost limit.

Every chat model of the app carries the callback handler `UsageTracker` (see
`app/llm.py` and `app/triage.py`). LangChain tells a callback handler when a
model call starts and when it ends, so this one module sees every call, from
whichever node or agent it is made:

- before a call (`on_chat_model_start`): if today's cost has reached the
  limit, the call is refused with `CostLimitReached`. This also stops an agent
  that runs in circles in the middle of its run. Otherwise the handler notes
  who makes the call (the "source", see `_source`);
- after a call (`on_llm_end`): the tokens and the cost of the call are added
  to today's totals and to the row of its source and model.

The embedding calls of the past-emails search are not chat calls and do not
pass through these callbacks. `planning/past_emails.py` reports them itself,
with `add`. They count toward the limit, but are never refused by it.

The cost is the one OpenRouter reports with every answer, in US dollars, so
there is no price table here. Everything is kept in a small JSON file,
`USAGE_FILE`, one entry per day: the totals of the day (the limit is checked
against them) and the same numbers split up by source and model:

    {"2026-12-10": {
        "calls": 3, "input_tokens": 3400, "output_tokens": 900, "cost": 0.0123,
        "breakdown": [
            {"source": "check_calendar", "model": "openai/gpt-4o-mini",
             "calls": 2, "input_tokens": 3000, "output_tokens": 900,
             "cost": 0.0122, "calls_without_cost": 0},
            {"source": "past_emails_search", "model": "openai/text-embedding-3-small",
             "calls": 1, "input_tokens": 400, "output_tokens": 0,
             "cost": 0.0001, "calls_without_cost": 0}
        ]}}

`calls_without_cost` says for how many of the calls no cost was reported;
they count as 0, so the cost of that row is then too low. A day written
before the breakdown existed has only the totals; it still loads (see
`_with_breakdown`).

The limit is the setting `daily_cost_limit` (admin page). It counts for the
whole app, not per user or per case. It is a safety net against a leak or an
endless loop, not a budget: in normal use it is not reached. Calls that are
already on their way when the limit is reached still finish, so the total can
end slightly above the limit.
"""

import json
import os
import threading
from datetime import date, timedelta

from langchain_core.callbacks import BaseCallbackHandler

from app.config import USAGE_FILE
from app.settings import get

# The graph runs model calls in parallel threads (the four checks), and all of
# them read and write the same file.
_lock = threading.Lock()

# The source of calls nobody named, and the key under which a caller outside
# the graph names itself (see `named`).
OTHER = "other"
_SOURCE_KEY = "usage_source"


class CostLimitReached(Exception):
    """Today's cost limit is reached: no more model calls today.

    A class of its own, so the graph can tell it from a network hiccup and
    does not try the step again (see `retry_on` in `planning/graph.py`).
    """


# ---------------------------------------------------------------------------
# The file
# ---------------------------------------------------------------------------
def _load() -> dict:
    """Every day in the file: {"YYYY-MM-DD": {calls, input_tokens, output_tokens, cost, breakdown}}."""
    if not USAGE_FILE.exists():
        return {}
    return json.loads(USAGE_FILE.read_text(encoding="utf-8"))


def _save(days: dict) -> None:
    """Write the file in one step (to a temporary file first, then renamed),
    so a program stopped halfway never leaves half a file behind."""
    USAGE_FILE.parent.mkdir(exist_ok=True)
    temporary = USAGE_FILE.with_suffix(".tmp")
    temporary.write_text(json.dumps(days, indent=2), encoding="utf-8")
    os.replace(temporary, USAGE_FILE)


def _empty() -> dict:
    """The numbers of a day, or of one row of the breakdown, without any call."""
    return {"calls": 0, "input_tokens": 0, "output_tokens": 0, "cost": 0.0}


def _with_breakdown(day: dict) -> dict:
    """Make sure a day has its breakdown, and return the day.

    A day written by an earlier version has only totals. Its calls cannot be
    told apart any more, so they become one row with the source "other" and
    no model: the rows then still add up to the totals.
    """
    if "breakdown" not in day:
        day["breakdown"] = []
        if day["calls"]:
            totals = {key: day[key] for key in _empty()}
            day["breakdown"].append({"source": OTHER, "model": "", **totals, "calls_without_cost": 0})
    return day


def add(source: str, model: str, input_tokens: int, output_tokens: int, cost: float | None) -> None:
    """Add one call to today's totals and to the row of its source and model.

    `cost` is None when the answer did not say what the call cost.
    """
    today_key = date.today().isoformat()
    with _lock:
        days = _load()
        day = _with_breakdown(days.setdefault(today_key, _empty()))
        row = next(
            (row for row in day["breakdown"] if row["source"] == source and row["model"] == model),
            None,
        )
        if row is None:
            row = {"source": source, "model": model, **_empty(), "calls_without_cost": 0}
            day["breakdown"].append(row)
        for numbers in (day, row):  # the same call goes into both
            numbers["calls"] += 1
            numbers["input_tokens"] += input_tokens
            numbers["output_tokens"] += output_tokens
            numbers["cost"] += cost or 0.0
        if cost is None:
            row["calls_without_cost"] += 1
        _save(days)


def today() -> dict:
    """Today's totals, the breakdown (most expensive row first), the limit,
    and whether the limit is reached."""
    with _lock:
        day = _with_breakdown(_load().get(date.today().isoformat(), _empty()))
    day["breakdown"].sort(key=lambda row: row["cost"], reverse=True)
    limit = get("daily_cost_limit")
    return {**day, "limit": limit, "limit_reached": day["cost"] >= limit}


def _combined(days: list[dict]) -> dict:
    """Several days added up into one: totals, and a breakdown in which the
    rows of the same source and model are merged (most expensive first)."""
    result = {**_empty(), "breakdown": []}
    rows = {}  # (source, model) -> merged row
    for day in days:
        for key in _empty():
            result[key] += day[key]
        for row in _with_breakdown(day)["breakdown"]:
            merged = rows.setdefault(
                (row["source"], row["model"]),
                {"source": row["source"], "model": row["model"], **_empty(), "calls_without_cost": 0},
            )
            for key in (*_empty(), "calls_without_cost"):
                merged[key] += row[key]
    result["breakdown"] = sorted(rows.values(), key=lambda row: row["cost"], reverse=True)
    return result


def summary() -> dict:
    """What the admin page shows: today (with the limit), the last 7 days
    (today and the 6 days before it), and every day in the file.

    The total also says since when it counts (`since`, "YYYY-MM-DD"): the
    first day with at least one call, or None if there is none yet."""
    with _lock:
        days = _load()
    week_start = (date.today() - timedelta(days=6)).isoformat()
    # The keys are "YYYY-MM-DD", so comparing them as text compares the dates.
    last_7_days = [day for key, day in days.items() if key >= week_start]
    return {
        "today": today(),
        "last_7_days": _combined(last_7_days),
        "total": {
            **_combined(list(days.values())),
            "since": min((key for key, day in days.items() if day["calls"]), default=None),
        },
    }


def limit_reached() -> bool:
    """True once today's cost has reached the daily limit."""
    return today()["limit_reached"]


def limit_message() -> str:
    """What a volunteer reads when the limit stops the assistant."""
    return (
        f"Today's cost limit of ${get('daily_cost_limit'):.2f} for the AI models is reached. "
        "The assistant works again tomorrow. The limit can be raised on the admin page "
        "(Daily cost limit)."
    )


# ---------------------------------------------------------------------------
# Who made a call
# ---------------------------------------------------------------------------
def named(source: str) -> dict:
    """A run config that names the source of a model call made outside the graph:

        model.invoke(messages, usage.named("related_case"))

    Inside the graph this is not needed: the node is the source.
    """
    return {"metadata": {_SOURCE_KEY: source}}


def _source(metadata: dict) -> str:
    """Who makes a model call, from the metadata LangChain hands to callbacks.

    - Inside the graph: the node of OUR graph. LangGraph puts the path of the
      call into `langgraph_checkpoint_ns`, outermost first, e.g.
      "classify_email:<id>" for a plain node, and
      "check_calendar:<id>|model:<id>" for a call an agent makes inside our
      node `check_calendar` (an agent is a small graph of its own, with a
      node called `model`). The first name is therefore always our node.
      `langgraph_node` would not do: for an agent it says "model".
    - Outside the graph: the name the caller gave with `named`.
    - Otherwise "other".
    """
    path = metadata.get("langgraph_checkpoint_ns") or ""
    node = path.split("|")[0].split(":")[0]
    return node or metadata.get(_SOURCE_KEY) or OTHER


class UsageTracker(BaseCallbackHandler):
    """Counts the tokens and cost of every model call, and enforces the limit."""

    # Without this, LangChain only logs an error raised in a handler and
    # makes the model call anyway.
    raise_error = True

    def __init__(self) -> None:
        # The calls on their way: {run_id: (source, configured model name)}.
        # LangChain gives every call a `run_id`, the same at its start and
        # its end; the metadata that says who is calling only comes at the start.
        self._running: dict = {}

    def on_chat_model_start(self, serialized, messages, *, run_id, metadata=None, **kwargs) -> None:
        """Before a call: refuse it if today's limit is reached, else note who calls."""
        if limit_reached():
            raise CostLimitReached(limit_message())
        metadata = metadata or {}
        self._running[run_id] = (_source(metadata), metadata.get("ls_model_name") or "")

    def on_llm_error(self, error, *, run_id, **kwargs) -> None:
        """A call that failed: nothing to count, forget it."""
        self._running.pop(run_id, None)

    def on_llm_end(self, response, *, run_id, **kwargs) -> None:
        """After a call: add its tokens and cost to today's numbers.

        `response` is an `LLMResult`; its generations hold the answer message.
        The token counts are in `message.usage_metadata`, the cost (as
        reported by OpenRouter) in `message.response_metadata["token_usage"]["cost"]`,
        the model that answered in `message.response_metadata["model_name"]`.
        Anything missing counts as 0, so an unusual answer never breaks a run.
        """
        source, model = self._running.pop(run_id, (OTHER, ""))
        input_tokens = output_tokens = 0
        cost = None  # stays None if the answer reports no cost
        for generations in response.generations:
            for generation in generations:
                message = getattr(generation, "message", None)
                if message is None:
                    continue
                tokens = getattr(message, "usage_metadata", None) or {}
                input_tokens += tokens.get("input_tokens") or 0
                output_tokens += tokens.get("output_tokens") or 0
                answer = message.response_metadata or {}
                model = answer.get("model_name") or model
                reported = (answer.get("token_usage") or {}).get("cost")
                if reported is not None:
                    cost = (cost or 0.0) + reported
        add(source, model or "unknown", input_tokens, output_tokens, cost)


# One handler for all models. It only remembers the calls on their way;
# everything else is in the file.
tracker = UsageTracker()
