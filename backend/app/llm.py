"""The chat model used by the event-planning graph."""

from functools import lru_cache

from langchain_openai import ChatOpenAI

from app.config import AGENT_MODEL, OPENROUTER_API_KEY, OPENROUTER_BASE_URL


@lru_cache  # build the model once and reuse it in every node
def get_model() -> ChatOpenAI:
    """Return the model, reached through OpenRouter."""
    if not OPENROUTER_API_KEY:
        raise RuntimeError(
            "OPENROUTER_API_KEY is missing. Copy .env.example to .env and add your key."
        )
    return ChatOpenAI(
        model=AGENT_MODEL,
        base_url=OPENROUTER_BASE_URL,
        api_key=OPENROUTER_API_KEY,
    )
