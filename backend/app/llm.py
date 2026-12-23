"""The chat model used by the event-planning graph.

Every model carries the usage tracker (`app/usage.py`): it counts the tokens
and cost of each call, and refuses calls once today's cost limit is reached.
"""

from functools import lru_cache

from langchain_openai import ChatOpenAI

from app.config import OPENROUTER_API_KEY, OPENROUTER_BASE_URL
from app.settings import get
from app.usage import tracker


def get_model() -> ChatOpenAI:
    """Return the agent model chosen on the admin page, reached through OpenRouter."""
    return _build(get("agent_model"))


@lru_cache  # build each model once and reuse it in every node
def _build(name: str) -> ChatOpenAI:
    if not OPENROUTER_API_KEY:
        raise RuntimeError(
            "OPENROUTER_API_KEY is missing. Copy .env.example to .env and add your key."
        )
    return ChatOpenAI(
        model=name,
        base_url=OPENROUTER_BASE_URL,
        api_key=OPENROUTER_API_KEY,
        temperature=0,  # fixed on purpose: the same email should get the same answer
        callbacks=[tracker],  # counts tokens and cost, enforces the daily limit
    )
