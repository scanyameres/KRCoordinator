"""The API: the door through which the web interface reaches the Python code.

Run from the `backend` folder:

    uv run uvicorn app.api:app --reload

Each function below answers one web address. The interface (in `frontend/`)
calls these addresses and receives JSON. Open http://localhost:8000/docs to
see and try every address in the browser.

The actions (start, review, reply) return immediately, while the graph keeps
working in the background. The interface then asks `GET /api/cases/{id}`
about twice a second to show the progress.
"""

from typing import Literal

from fastapi import FastAPI, HTTPException
from pydantic import BaseModel

from app.emails import get_email, load_emails
from app.planning import cases
from app.planning.graph import graph_diagram

app = FastAPI(title="KRCoordinator")


# --- What the interface sends with an action. FastAPI checks it for us. ----
class ReviewAnswer(BaseModel):
    action: Literal["approve", "edit", "revise", "reject"]
    text: str = ""  # the edited reply ("edit") or the change request ("revise")


class OrganiserReply(BaseModel):
    text: str


def find_email(case_id: str) -> dict:
    """Return the email that started this case, or answer 404 (not found)."""
    email = get_email(case_id)
    if email is None:
        raise HTTPException(status_code=404, detail="There is no such email.")
    return email


def perform(action, *args) -> dict:
    """Run a case action; an action that does not fit the status answers 409."""
    try:
        action(*args)
    except cases.CaseError as error:
        raise HTTPException(status_code=409, detail=str(error))
    return {"ok": True}


# --- Reading ---------------------------------------------------------------
@app.get("/api/emails")
def list_emails() -> list[dict]:
    """All emails, each with the status of its case."""
    return [{**email, "status": cases.case_status(email["id"])} for email in load_emails()]


@app.get("/api/graph")
def get_graph_diagram() -> dict:
    """The graph as Mermaid text, for the diagram in the interface."""
    return {"mermaid": graph_diagram(cases.get_graph())}


@app.get("/api/cases/{case_id}")
def get_case(case_id: str) -> dict:
    """Everything about one case: conversation, details, checks, draft, progress."""
    find_email(case_id)
    return cases.case_view(case_id)


# --- Actions ---------------------------------------------------------------
@app.post("/api/cases/{case_id}/start")
def start_case(case_id: str) -> dict:
    """Let the assistant work on the email."""
    return perform(cases.start, case_id, find_email(case_id))


@app.post("/api/cases/{case_id}/review")
def review_case(case_id: str, answer: ReviewAnswer) -> dict:
    """Pass the volunteer's decision about the draft to the waiting graph."""
    find_email(case_id)
    if answer.action in ("edit", "revise") and not answer.text.strip():
        raise HTTPException(status_code=422, detail="This action needs a text.")
    return perform(cases.answer_review, case_id, answer.model_dump())


@app.post("/api/cases/{case_id}/reply")
def reply_to_case(case_id: str, reply: OrganiserReply) -> dict:
    """Add the organiser's answer (typed in by hand for now) and run again."""
    find_email(case_id)
    if not reply.text.strip():
        raise HTTPException(status_code=422, detail="The answer is empty.")
    return perform(cases.add_reply, case_id, reply.text.strip())


@app.post("/api/cases/{case_id}/retry")
def retry_case(case_id: str) -> dict:
    """Continue after an error, from the last saved step."""
    find_email(case_id)
    return perform(cases.retry, case_id)


@app.delete("/api/cases/{case_id}")
def reset_case(case_id: str) -> dict:
    """Forget the case, so the email can be started from scratch."""
    find_email(case_id)
    return perform(cases.reset, case_id)
