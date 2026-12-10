"""Token usage and cost per day, and the daily cost limit.

Every chat model of the app carries the callback handler `UsageTracker` (see
`app/llm.py` and `app/triage.py`). LangChain tells a callback handler when a
model call starts and when it ends, so this one module sees every call, from
whichever node or agent it is made:

- before a call (`on_chat_model_start`): if today's cost has reached the
  limit, the call is refused with `CostLimitReached`. This also stops an agent
  that runs in circles in the middle of its run;
- after a call (`on_llm_end`): the tokens and the cost of the call are added
  to today's totals.

The cost is the one OpenRouter reports with every answer, in US dollars, so
there is no price table here. The totals are kept in a small JSON file,
`USAGE_FILE`, one entry per day:

    {"2026-12-10": {"calls": 12, "input_tokens": 3400, "output_tokens": 900, "cost": 0.0123}}

The limit is the setting `daily_cost_limit` (admin page). It counts for the
whole app, not per user or per case. It is a safety net against a leak or an
endless loop, not a budget: in normal use it is not reached. Calls that are
already on their way when the limit is reached still finish, so the total can
end slightly above the limit.

Not counted: the embedding calls of the past-emails search
(`planning/past_emails.py`). They are not chat calls, so they do not pass
through these callbacks; they cost a small fraction of a chat call.
"""

import json
import os
import threading
from datetime import date

from langchain_core.callbacks import BaseCallbackHandler

from app.config import USAGE_FILE
from app.settings import get

# The graph runs model calls in parallel threads (the four checks), and all of
# them read and write the same file.
_lock = threading.Lock()


class CostLimitReached(Exception):
    """Today's cost limit is reached: no more model calls today.

    A class of its own, so the graph can tell it from a network hiccup and
    does not try the step again (see `retry_on` in `planning/graph.py`).
    """


def _load() -> dict:
    """The totals of every day: {"YYYY-MM-DD": {calls, input_tokens, output_tokens, cost}}."""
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
    """The totals of a day without any call."""
    return {"calls": 0, "input_tokens": 0, "output_tokens": 0, "cost": 0.0}


def add(input_tokens: int, output_tokens: int, cost: float) -> None:
    """Add one model call to today's totals."""
    day = date.today().isoformat()
    with _lock:
        days = _load()
        totals = days.setdefault(day, _empty())
        totals["calls"] += 1
        totals["input_tokens"] += input_tokens
        totals["output_tokens"] += output_tokens
        totals["cost"] += cost
        _save(days)


def today() -> dict:
    """Today's totals, the limit, and whether the limit is reached."""
    with _lock:
        totals = _load().get(date.today().isoformat(), _empty())
    limit = get("daily_cost_limit")
    return {**totals, "limit": limit, "limit_reached": totals["cost"] >= limit}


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


class UsageTracker(BaseCallbackHandler):
    """Counts the tokens and cost of every model call, and enforces the limit."""

    # Without this, LangChain only logs an error raised in a handler and
    # makes the model call anyway.
    raise_error = True

    def on_chat_model_start(self, serialized, messages, **kwargs) -> None:
        """Before a call: refuse it if today's limit is reached."""
        if limit_reached():
            raise CostLimitReached(limit_message())

    def on_llm_end(self, response, **kwargs) -> None:
        """After a call: add its tokens and cost to today's totals.

        `response` is an `LLMResult`; its generations hold the answer message.
        The token counts are in `message.usage_metadata`, the cost (as
        reported by OpenRouter) in `message.response_metadata["token_usage"]["cost"]`.
        Anything missing counts as 0, so an unusual answer never breaks a run.
        """
        input_tokens = output_tokens = 0
        cost = 0.0
        for generations in response.generations:
            for generation in generations:
                message = getattr(generation, "message", None)
                if message is None:
                    continue
                tokens = getattr(message, "usage_metadata", None) or {}
                input_tokens += tokens.get("input_tokens") or 0
                output_tokens += tokens.get("output_tokens") or 0
                reported = (message.response_metadata or {}).get("token_usage") or {}
                cost += reported.get("cost") or 0.0
        add(input_tokens, output_tokens, cost)


# One handler for all models: it keeps nothing itself, everything is in the file.
tracker = UsageTracker()
