"""The chat model used by the event-planning graph."""

from functools import lru_cache

from langchain_openai import ChatOpenAI

from app.config import OPENROUTER_API_KEY, OPENROUTER_BASE_URL
from app.settings import get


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
    )
