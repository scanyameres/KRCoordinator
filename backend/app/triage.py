"""Triage: what is an email conversation mainly about?

This is a single LLM call with structured output, not an agent: there is
nothing to look up and no loop, only a classification. It is the first step
of the graph (`classify_email` in `planning/nodes.py`), and it decides which
path a case takes: the event checks, or a general answer. The same call also
says whether the answer will take the team some days (`needs_time`); only
then is a first short reply sent (`auto_response`).

One category is a scope check: `not_relevant` marks emails that ask the
Kulturraum for nothing (payment confirmations, bills of its own purchases,
newsletters, advertising, spam). The graph ends right after triage for them:
no reply, no draft. A volunteer deals with them outside the tool.

"Structured output" here uses function calling. The model is given the
`TriageResult` schema as if it were a tool and must "call" it; LangChain then
parses the arguments into a `TriageResult` object. No tool is ever executed.

The categories follow the request types in
`backend/knowledge/email_handling_guide.md`.
"""

from functools import lru_cache
from typing import Literal

from langchain_openai import ChatOpenAI
from pydantic import BaseModel, Field

from app.config import OPENROUTER_API_KEY, OPENROUTER_BASE_URL
from app.settings import get, prompt
from app.usage import named, tracker

# The category that sends a case through the event checks.
EVENT = "event_planning"
# The category of emails the assistant ignores (the scope check).
NOT_RELEVANT = "not_relevant"


class TriageResult(BaseModel):
    """The label for one conversation. The field descriptions are sent to the model."""

    category: Literal[
        "event_planning",
        "participation",
        "accessibility",
        "equipment",
        "financing",
        "flyer",
        "other",
        "not_relevant",
    ] = Field(
        description=(
            "'event_planning': the sender wants to host an event at the "
            "Kulturraum, book or reserve the room, or change or cancel an event "
            "of theirs. "
            "'participation': joining, attending, registering for an event, or tickets. "
            "'accessibility': access and mobility questions. "
            "'equipment': questions about furniture or technology, without a booking. "
            "'financing': a person asking about donations, receipts, funding, "
            "invoices or payments. "
            "'flyer': a flyer or poster. "
            "'other': everything else a person asks or offers, for example offers "
            "to volunteer or general questions. "
            "'not_relevant': nothing to answer, because nobody asks the Kulturraum "
            "anything: automatic messages such as payment confirmations, bills or "
            "order and shipping notices for purchases the Kulturraum made, "
            "newsletters, advertising, and spam. When in doubt, do not choose "
            "'not_relevant': a person's request must never be ignored."
        )
    )
    reason: str = Field(description="One short sentence in English explaining the choice.")
    needs_time: bool = Field(
        description=(
            "Does the answer have to wait for a decision of the team? The "
            "assistant answers from the Kulturraum documents within a day; they "
            "cover the room, its furniture and technology, accessibility (step-free "
            "access, toilets), the address and how to get there, opening hours, "
            "house rules, how to take part in or sign up for an event, and flyers "
            "and posters. "
            "False for a question these documents answer, even if the answer "
            "needs looking up: then the real answer is the first reply. "
            "True only if a person has to decide or act first: a request to host, "
            "book, move or cancel an event; money (donations, receipts, invoices, "
            "funding); an offer to volunteer or to cooperate; a complaint; "
            "anything unusual or personal."
        )
    )
    event_wish: Literal["none", "change", "cancel"] = Field(
        default="none",
        description=(
            "What the organiser wants for their event now, after the latest email "
            "(wishes they gave up do not count).\n"
            "'cancel': they call off the whole event, or withdraw their request to "
            "host it. Not if they only drop one of several dates, or only ask "
            "whether they could cancel.\n"
            "'change': only if you are told below that the event is confirmed or "
            "was cancelled, with its details. They want anything about it to be "
            "different from those details: another date or time, a further or "
            "one fewer date, another number of people, other furniture, "
            "technology or access needs, entry fee, contact person, title or "
            "content; or they want a cancelled event after all. Also if they ask "
            "whether such a change is possible, or agree to a new date discussed "
            "in the emails that is not in the calendar yet.\n"
            "'none': everything else: a new request, a thank-you, a question "
            "that changes nothing, or they keep the event as it is confirmed."
        ),
    )


def build_triage_model():
    """Return the model chosen on the admin page, set up to always answer with a `TriageResult`."""
    return _triage_model(get("triage_model"))


@lru_cache  # build each model once; a new name on the admin page builds a new one
def _triage_model(name: str):
    if not OPENROUTER_API_KEY:
        raise RuntimeError(
            "OPENROUTER_API_KEY is missing. Copy .env.example to .env and add your key."
        )

    llm = ChatOpenAI(
        model=name,
        base_url=OPENROUTER_BASE_URL,
        api_key=OPENROUTER_API_KEY,
        temperature=0,  # fixed on purpose: the same email should get the same answer
        callbacks=[tracker],  # counts tokens and cost, enforces the daily limit
    )
    return llm.with_structured_output(TriageResult, method="function_calling")


def classify_conversation(
    conversation: str, source: str | None = None, event_note: str = ""
) -> TriageResult:
    """Label a conversation. `conversation` holds the emails in <email> tags.

    `source` names the caller for the cost table (`app/usage.py`) when the
    call is not made by a node of the graph; a node needs no name.
    `event_note` says where the event of the conversation stands, if it is
    confirmed or was cancelled (needed for `event_wish`).
    """
    system = "\n\n".join(part for part in (prompt("triage_system"), event_note) if part)
    return build_triage_model().invoke(
        [
            {"role": "system", "content": system},
            {"role": "user", "content": conversation},
        ],
        named(source) if source else None,
    )
