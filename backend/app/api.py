"""The API: the door through which the web interface reaches the Python code.

Run from the `backend` folder:

    uv run uvicorn app.api:app --reload

Each function below answers one web address. The interface (in `frontend/`)
calls these addresses and receives JSON. Open http://localhost:8000/docs to
see and try every address in the browser.

The actions (start, review, reply) return immediately, while the graph keeps
working in the background. The interface then asks `GET /api/cases/{id}`
about twice a second to show the progress.

The interface always uses the id of the selected email. An email that was
added to an existing case leads to that case (`cases.case_for_email`).

Every address needs a signed-in user, except the few in `auth.PUBLIC_PATHS`
and the help pages at /api/help/ (see the end of this file).
"""

from typing import Literal

from fastapi import Depends, FastAPI, HTTPException, Request, Response
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from app import admin, auth, reports, settings, usage
from app.config import USER_HELP_DIR
from app.emails import get_email, load_emails, mark_read
from app.planning import cases
from app.planning.diagram import compact_diagram, graph_diagram_detailed, node_descriptions
from app.calendar_store import load_events, save_events
from app.planning import past_emails
from app.planning.knowledge import document_list, document_text, save_document
from app.planning.memory import list_facts, save_facts
from app.planning.matching import find_related_case

# `auth.require_user` runs before every function below: 401 if not signed in.
app = FastAPI(title="KRCoordinator", dependencies=[Depends(auth.require_user)])


# --- What the interface sends with an action. FastAPI checks it for us. ----
class ReviewAnswer(BaseModel):
    # "details": "Save details" in the right column (values set and doubts
    # accepted by staff). Checked in `cases.check_review_answer`.
    action: Literal["approve", "edit", "revise", "reject", "details"]
    text: str = ""  # the edited reply ("edit") or the change request ("revise")
    # "approve"/"edit": False = "Send without confirming yet" (no calendar entry).
    confirm: bool = True
    # "details": {detail name: new value}; "" removes the staff value.
    details: dict[str, str | bool | None] = {}
    # "details": the doubts staff accept, as keys, e.g. "check:infrastructure_check".
    accept: list[str] = []
    # The volunteer confirmed the warning about accepting a taken date.
    # See `cases.risky_accepts`.
    confirm_risk: bool = False


class LoginData(BaseModel):
    name: str
    password: str


class OrganiserReply(BaseModel):
    text: str


class CalendarDecision(BaseModel):
    type: Literal["approve", "reject"]
    message: str = ""  # why it was rejected (optional); the agent reads it


class CalendarAnswer(BaseModel):
    decisions: list[CalendarDecision]  # one per proposed change, in the same order


class KnowledgeChoice(BaseModel):
    action: Literal["keep", "edit", "discard"]
    fact: str = ""  # the fact as it should be stored (possibly changed: "edit")
    until: str | None = None  # YYYY-MM-DD, or None: valid until removed


class KnowledgeAnswer(BaseModel):
    choices: list[KnowledgeChoice]  # one per note, in the same order
    back_to_draft: bool = False  # the volunteer was mistaken: back to the draft


DATE = r"^\d{4}-\d{2}-\d{2}$"
TIME = r"^\d{2}:\d{2}$"


class CalendarEvent(BaseModel):
    id: str | None = None  # empty for an event the volunteer just added
    date: str = Field(pattern=DATE)
    start: str = Field(pattern=TIME)
    end: str = Field(pattern=TIME)
    title: str = Field(min_length=1)
    case_id: str | None = None  # the conversation the event belongs to, if any


class TemporaryFact(BaseModel):
    fact: str = Field(min_length=1)
    until: str | None = Field(None, pattern=DATE)  # the last day; None: until removed
    source: str | None = None
    added: str | None = None


class DocumentText(BaseModel):
    text: str  # the whole document, as edited on the admin page


class ProblemReport(BaseModel):
    kind: Literal["problem", "suggestion"] = "problem"
    note: str = ""  # the volunteer's words (may be empty for a problem, not for a suggestion)
    page: Literal["cases", "admin"]
    email_id: str | None = None  # the selected email, if any
    client: dict = {}  # what the interface showed (error message, language, ...)


class AttachRequest(BaseModel):
    case_id: str  # the case the email belongs to


def find_email(email_id: str) -> dict:
    """Return the email, or answer 404 (not found)."""
    email = get_email(email_id)
    if email is None:
        raise HTTPException(status_code=404, detail="There is no such email.")
    return email


def find_case(email_id: str) -> str:
    """Return the id of the case the email belongs to."""
    find_email(email_id)
    return cases.case_for_email(email_id)


def perform(action, *args) -> dict:
    """Run a case action; an action that does not fit the status answers 409."""
    try:
        action(*args)
    except cases.CaseError as error:
        raise HTTPException(status_code=409, detail=str(error))
    return {"ok": True}


def save(function, entries: list[dict]) -> dict:
    """Store an edited list; an entry that makes no sense answers 422."""
    try:
        function(entries)
    except ValueError as error:  # e.g. the 31st of February
        raise HTTPException(status_code=422, detail=str(error))
    return {"ok": True}


# --- Sign-in (`app/auth.py`) -------------------------------------------------
@app.post("/api/login")
def login(data: LoginData, request: Request, response: Response) -> dict:
    """Check name and password; if right, the browser gets the session cookie."""
    result = auth.sign_in(data.name, data.password)
    if result is None:
        raise HTTPException(status_code=401, detail="Wrong user or password.")
    user, token = result
    response.set_cookie(
        auth.COOKIE,
        token,
        max_age=auth.SESSION_SECONDS,
        httponly=True,  # scripts in the page cannot read it
        samesite="strict",  # other websites cannot make the browser send it
        secure=request.url.scheme == "https",  # once hosted: never sent unencrypted
    )
    return {"name": user}


@app.post("/api/logout")
def logout(request: Request, response: Response) -> dict:
    """End the session, here and in the browser."""
    auth.sign_out(request.cookies.get(auth.COOKIE, ""))
    response.delete_cookie(auth.COOKIE)
    return {"ok": True}


@app.get("/api/session")
def session(request: Request) -> dict:
    """Who is signed in: {"name": ...}, or null. Asked when the page opens."""
    return {"name": auth.current_user(request)}


# --- Reading ---------------------------------------------------------------
@app.get("/api/emails")
def list_emails() -> list[dict]:
    """All emails, each with its case and the status of that case."""
    result = []
    for email in load_emails():
        case_id = cases.case_for_email(email["id"])
        result.append({
            **email,
            "case_id": case_id,
            "status": cases.case_status(case_id),
            # "confirmed" or "confirmed_by_staff" once the event is in the calendar.
            "event_status": cases.event_status(case_id),
            # The case waits for a staff decision (a marker in the list).
            "staff_to_decide": cases.staff_to_decide(case_id),
        })
    return result


@app.post("/api/emails/{email_id}/read")
def read_email(email_id: str) -> dict:
    """A volunteer opened the email: mark it as read (also in the webmail)."""
    find_email(email_id)
    mark_read([email_id])
    return {"ok": True}


@app.get("/api/emails/{email_id}/related")
def related_case(email_id: str) -> dict:
    """Ask the model whether a new email continues an open case (a suggestion)."""
    return find_related_case(find_email(email_id))


@app.post("/api/emails/{email_id}/attach")
def attach_email(email_id: str, request: AttachRequest) -> dict:
    """Add the email to an existing case and let the assistant work on it."""
    email = find_email(email_id)
    find_email(request.case_id)
    return perform(cases.attach_email, email, request.case_id)


@app.get("/api/knowledge/temporary")
def temporary_information() -> list[dict]:
    """The staff's facts: without an end date first, then latest end date first."""
    return list_facts()


@app.get("/api/calendar")
def calendar() -> list[dict]:
    """The events in the calendar, for the calendar preview in the interface."""
    return load_events()


@app.get("/api/calendar/holds")
def calendar_holds() -> list[dict]:
    """Dates held for event requests still in planning (orange, tentative).

    Kept apart from /api/calendar: they are worked out from the open cases,
    not stored, so the calendar editor never saves them.
    """
    return cases.tentative_holds()


@app.put("/api/knowledge/temporary")
def edit_temporary_information(facts: list[TemporaryFact]) -> dict:
    """Replace the temporary facts with the list a volunteer edited."""
    return save(save_facts, [fact.model_dump() for fact in facts])


@app.put("/api/calendar")
def edit_calendar(events: list[CalendarEvent]) -> dict:
    """Replace the calendar with the list a volunteer edited."""
    return save(save_events, [event.model_dump() for event in events])


@app.get("/api/graph")
def get_graph_diagram(
    request: Request, detailed: bool = False, language: Literal["en", "de"] = "en"
) -> dict:
    """The graph, for the diagram at the top of the page.

    Main page: the compact diagram as data to draw ("layout": boxes, nodes
    and arrows at fixed places, labels in `language`), with a sentence per
    node saying what it does, shown when the mouse is over it.
    `?detailed=true` (admin page): every node and edge with their real
    names, as Mermaid text. The compact one is also on the locked page, so
    it works without signing in; the detailed one does not."""
    if detailed:
        if auth.current_user(request) is None:
            raise HTTPException(status_code=401, detail="Please sign in.")
        return {"mermaid": graph_diagram_detailed(cases.get_graph())}
    return {
        "layout": compact_diagram(cases.get_graph(), language),
        "descriptions": node_descriptions(language),
    }


# --- Admin page --------------------------------------------------------------
@app.get("/api/settings")
def list_settings() -> list[dict]:
    """Every setting (models, limits, thresholds, prompts) with value and default."""
    return settings.all_settings()


@app.put("/api/settings")
def edit_settings(values: dict[str, str | int | float]) -> dict:
    """Store changed settings, e.g. {"agent_model": "...", "retry_attempts": 2}.

    All values are checked first; if one is wrong, nothing is stored (422).
    """
    try:
        settings.save(values)
    except ValueError as error:
        raise HTTPException(status_code=422, detail=str(error))
    if "retry_attempts" in values:
        # The number of attempts is fixed when the graph is built: build it
        # again. A run already going on finishes with the old graph.
        cases.get_graph.cache_clear()
    return {"ok": True}


@app.get("/api/system")
def get_system() -> dict:
    """Read-only details for the admin page: status, storage, and what each
    node of the graph uses (`app/admin.py`)."""
    return {"status": admin.system_status(), "nodes": admin.NODES}


@app.get("/api/documents")
def list_documents() -> dict:
    """The Kulturraum documents (name, size, last change) and a summary of the
    search index of past emails. The index is only shown, never edited here."""
    return {"documents": document_list(), "past_emails_index": past_emails.index_summary()}


@app.get("/api/documents/{name}")
def get_document(name: str) -> dict:
    """The whole text of one document, to edit it on the admin page."""
    try:
        return {"name": name, "text": document_text(name)}
    except ValueError as error:
        raise HTTPException(status_code=404, detail=str(error))


@app.put("/api/documents/{name}")
def edit_document(name: str, document: DocumentText) -> dict:
    """Replace a document; the old text is kept in backend/data/document_history."""
    try:
        save_document(name, document.text)
    except ValueError as error:
        raise HTTPException(status_code=422, detail=str(error))
    return {"ok": True}


@app.post("/api/reports")
def report_problem(report: ProblemReport) -> dict:
    """"Report a problem" / "Share a suggestion": save a snapshot for review
    later (`app/reports.py`). A suggestion without a comment gets 422."""
    try:
        name = reports.save_report(report.kind, report.note.strip(), report.page, report.client, report.email_id)
    except ValueError as error:
        raise HTTPException(status_code=422, detail=str(error))
    return {"ok": True, "file": name}


@app.get("/api/usage")
def get_usage() -> dict:
    """Model calls, tokens and cost for three periods: `today` (with the daily
    cost limit and whether it is reached), `last_7_days` and `total`. Each is
    also split up by who caused the calls and with which model (`breakdown`)
    (`app/usage.py`). Shown on the admin page."""
    return usage.summary()


@app.get("/api/cases/{email_id}")
def get_case(email_id: str) -> dict:
    """Everything about one case: conversation, details, checks, draft, progress."""
    return cases.case_view(find_case(email_id))


# --- Actions ---------------------------------------------------------------
@app.post("/api/cases/{email_id}/start")
def start_case(email_id: str) -> dict:
    """Let the assistant work on the email, as a new case."""
    return perform(cases.start, find_case(email_id), find_email(email_id))


@app.post("/api/cases/{email_id}/review")
def review_case(email_id: str, answer: ReviewAnswer) -> dict:
    """Pass the volunteer's decision about the draft to the waiting graph."""
    case_id = find_case(email_id)
    if answer.action in ("edit", "revise") and not answer.text.strip():
        raise HTTPException(status_code=422, detail="This action needs a text.")
    return perform(cases.answer_review, case_id, answer.model_dump(), "draft")


@app.post("/api/cases/{email_id}/knowledge")
def review_knowledge(email_id: str, answer: KnowledgeAnswer) -> dict:
    """Pass the volunteer's decisions about the facts found in their input."""
    case_id = find_case(email_id)
    for choice in answer.choices:
        if choice.action != "discard" and not choice.fact.strip():
            raise HTTPException(status_code=422, detail="A kept fact cannot be empty.")
    return perform(cases.answer_review, case_id, answer.model_dump(), "knowledge")


@app.post("/api/cases/{email_id}/calendar")
def approve_calendar_changes(email_id: str, answer: CalendarAnswer) -> dict:
    """Pass the volunteer's approval or rejection of each proposed calendar change."""
    case_id = find_case(email_id)
    # Without a reason, the middleware tells the agent itself not to try again.
    decisions = [
        {"type": d.type, "message": d.message.strip()} if d.message.strip() else {"type": d.type}
        for d in answer.decisions
    ]
    return perform(cases.answer_review, case_id, {"decisions": decisions}, "calendar")


@app.post("/api/cases/{email_id}/reply")
def reply_to_case(email_id: str, reply: OrganiserReply) -> dict:
    """Add the organiser's answer (typed in by hand for now) and run again."""
    case_id = find_case(email_id)
    if not reply.text.strip():
        raise HTTPException(status_code=422, detail="The answer is empty.")
    return perform(cases.add_reply, case_id, reply.text.strip())


@app.post("/api/cases/{email_id}/retry")
def retry_case(email_id: str) -> dict:
    """Continue after an error, from the last saved step."""
    case_id = find_case(email_id)
    return perform(cases.retry, case_id)


@app.delete("/api/cases/{email_id}")
def reset_case(email_id: str) -> dict:
    """Forget the case, so its emails can be started from scratch."""
    case_id = find_case(email_id)
    return perform(cases.reset, case_id)


@app.delete("/api/cases")
def reset_all_cases() -> dict:
    """Forget every case, so all emails can be started from scratch."""
    return perform(cases.reset_all)


# --- The help pages ----------------------------------------------------------
# The user guide, the one-page overviews and the intro films are plain files in
# docs/user/. They are served as they are: /api/help/ shows docs/user/index.html.
# The "Help" button in the header of the interface opens this address.
# A mounted folder is not one of the functions above, so `auth.require_user`
# does not run for it: the help can be read without signing in. That is
# intended. It only contains invented example emails.
app.mount("/api/help", StaticFiles(directory=USER_HELP_DIR, html=True), name="help")
