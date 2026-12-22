"""Does a new email continue an existing case?

First the email headers: an email written with "Reply" names the emails it
answers (`references`, read in `mailbox.py`). If one of them belongs to an
open case, the email belongs there too: certain, and no model is needed
(`case_from_headers`).

Otherwise a model decides. Organisers sometimes write a new email instead of
answering, with a new subject, or reuse a subject like "Event" for a
different event. The same person may also propose several similar events. So
the model reads the email and a summary of every open case. Two cheap checks
(same sender address, same subject) are passed to it as hints, not as the
answer.

The result is only a suggestion: the volunteer confirms it in the interface
before the email is added to a case (`cases.attach_email`).

This is not a node of the event-planning graph: the graph always works on one
known case, and this step decides which case that is, before the graph runs.
"""

import re

from pydantic import BaseModel, Field

from app import usage
from app.llm import get_model
from app.emails import load_emails
from app.planning.cases import case_for_email, open_cases
from app.settings import get, prompt

class CaseMatch(BaseModel):
    """The model's judgement. The field descriptions are sent to the model."""

    case_id: str | None = Field(
        None, description="The id of the case this email continues, or empty if it starts something new."
    )
    confidence: float = Field(ge=0.0, le=1.0, description="How sure you are, from 0.0 to 1.0.")
    reason: str = Field(description="One or two sentences in English for the volunteer.")


def address(sender: str) -> str:
    """'Maren Oltmann <maren@example.org>' -> 'maren@example.org'."""
    match = re.search(r"<([^>]+)>", sender)
    return (match.group(1) if match else sender).strip().lower()


def bare_subject(subject: str) -> str:
    """Drop 'Re:', 'AW:', 'Fwd:' and the like, for comparing subjects."""
    return re.sub(r"^((re|aw|fw|fwd|wg)\s*:\s*)+", "", subject.strip(), flags=re.IGNORECASE).lower()


def hints(email: dict, case: dict) -> list[str]:
    """The cheap checks: facts that make a match more likely, nothing more."""
    found = []
    if address(email["sender"]) == address(case["sender"]):
        found.append("same sender address")
    if bare_subject(email["subject"]) == bare_subject(case["subject"]):
        found.append("same subject")
    return found


def case_text(case: dict, case_hints: list[str]) -> str:
    """One open case, summarised for the prompt."""
    event = {name: value for name, value in case["event"].items() if value is not None}
    details = "; ".join(f"{name}: {value}" for name, value in event.items()) or "none yet"
    recent = "\n---\n".join(text[: get("match_excerpt_chars")] for text in case["messages"][-2:])
    return (
        f'<case id="{case["id"]}">\n'
        f"From: {case['sender']}\nSubject: {case['subject']}\n"
        f"Hints: {', '.join(case_hints) or 'none'}\n"
        f"Event details so far: {details}\n"
        f"Latest messages:\n{recent}\n</case>"
    )


def case_from_headers(email: dict, case_ids: set[str]) -> str | None:
    """The open case this email answers, read from its headers, or None.

    Each id in `references` is the Message-ID of an earlier email; if that
    email is part of an open case, so is this one. The newest id is checked
    first. Our own replies are only simulated and have no Message-ID yet;
    the organiser's first email is in `references` all the same.
    """
    case_of_message = {e["message_id"]: case_for_email(e["id"]) for e in load_emails()}
    for message_id in reversed(email.get("references") or []):
        case_id = case_of_message.get(message_id)
        if case_id in case_ids:
            return case_id
    return None


def find_related_case(email: dict) -> dict:
    """Suggest which open case the email belongs to, if any.

    Returns {"case_id", "confidence", "reason", "cases"}: "cases" lists every
    open case (id and subject), so the volunteer can also choose another one.
    """
    cases = [case for case in open_cases() if case["id"] != email["id"]]
    choices = [{"id": case["id"], "subject": case["subject"], "status": case["status"]} for case in cases]
    if not cases:
        return {"case_id": None, "confidence": 1.0, "reason": "There are no open cases.", "cases": []}

    # A reply names the emails it answers: certain, free, no model needed.
    if case_id := case_from_headers(email, {case["id"] for case in cases}):
        return {
            "case_id": case_id,
            "confidence": 1.0,
            "reason": "This email is a reply in that conversation: its email headers name an email of the case.",
            "cases": choices,
        }

    request = (
        "Open cases:\n\n"
        + "\n\n".join(case_text(case, hints(email, case)) for case in cases)
        + f"\n\nNew email:\n<email>\nFrom: {email['sender']}\nSubject: {email['subject']}\n\n"
        + f"{email['body']}\n</email>"
    )
    model = get_model().with_structured_output(CaseMatch, method="function_calling")
    match = model.invoke(
        [{"role": "system", "content": prompt("match_system")}, {"role": "user", "content": request}],
        usage.named("related_case"),  # this call is not made by a node: name it for the cost table
    )

    # Never trust an id the model made up.
    if match.case_id not in {case["id"] for case in cases}:
        match.case_id = None
    return {**match.model_dump(), "cases": choices}
