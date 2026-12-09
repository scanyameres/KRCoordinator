# Architecture

Brief summary of the components, how they work together, and the major
decisions. Updated with every building block.

## Purpose

A coordination assistant for the Kulturraum. Volunteers use it to handle emails
from people who want to host an event: judge suitability, answer questions,
agree on a date, and prepare the event for publication. The assistant only
produces drafts; a human reviews everything before it is sent or published.

## Repository layout

```
backend/            everything Python: one uv project, one .venv
  app/              the application; run with `uv run python -m app.<module>` from backend/
    planning/       the event-planning graph (block 2)
    api.py          the API the web interface talks to (block 3)
  demos/            course exercises; not part of the application
  knowledge/        what the assistant knows about the Kulturraum: one Markdown
                    file per topic, compiled from the real documents
  sample_data/      invented emails and calendar
  data/             local case database, email links and sent replies,
                    created at run time, ignored by git
frontend/           the web interface (Node.js: React + Vite), block 3
  src/              App.jsx (the page), api.js (calls to the API), strings.js
                    (texts in English and German), components/ (parts of the page)
docs/               requirements, task description, architecture, task status
docker-compose.yml  local Postgres, used by block 1 only for now
start.bat           double-click to start the API and the interface and open the browser
```

`backend/` next to `frontend/` is the usual layout for an app with a Python
server and a Node.js interface: each side has its own dependencies and tools.
There is one Python environment only, in `backend/`; the course demos use it
too (`uv run python demos/<file>.py`).

## What exists today (block 1: triage)

```
sample_data/fake_emails.json
        |  app/seed.py
        v
  Postgres "emails" table  <----  app/run_triage.py  ---->  OpenRouter (LLM)
   (Docker container)               uses app/triage.py
```

| Part | File | What it does |
|---|---|---|
| Database | `docker-compose.yml` | Starts Postgres (with pgvector) in a Docker container on this computer |
| Settings | `backend/app/config.py` | Reads `.env`: OpenRouter key, model name, database address |
| Storage | `backend/app/db.py` | The `emails` table and the SQL to read and write it |
| Fake data | `backend/sample_data/fake_emails.json`, `backend/app/seed.py` | Five invented emails, loaded into the table |
| Triage | `backend/app/triage.py` | One structured-output LLM call: the kind of request (`event_planning`, `participation`, `accessibility`, `equipment`, `financing`, `flyer`, `other`), plus a reason. Also the first node of the graph (block 2) |
| Runner | `backend/app/run_triage.py` | Labels all unlabelled emails and prints the result |

Block 1 needs Docker (Postgres). Block 2 does not.

## What exists today (block 2: event-planning graph)

A LangGraph graph that handles one email conversation (a "case"), with
invented data and no Docker. Sending is simulated.

```
START -> classify_email -> acknowledge -(conditional edge)-+-> extract_event_details   (event request)
                                                           +-> answer_general_request -> human_review   (anything else)
extract_event_details
              |
              +-> check_values ---------+
              +-> check_calendar -------+-> decide -(conditional edge)-+-> draft_confirmation -+
              +-> check_infrastructure -+                              +-> draft_questions ----+-> human_review -> END
                                                                       +-> draft_decline ------+     |   ^
                                                                                                     |   |
             reject: END                  edit / revise: check_reviewer_input -> (facts found) review_knowledge
             approve: send_reply -> END                            |                                  |
                                                nothing found: revise_draft or send_reply    revise_draft, send_reply,
                                                                                             or back to human_review
```

One run of the graph handles one incoming email and pauses at `human_review`.
When the organiser answers, the graph runs again on the same thread, and the
saved state gives it the whole conversation.

| Part | File | What it does |
|---|---|---|
| State | `backend/app/planning/state.py` | `CaseState` (TypedDict with two reducers); `EventDetails`, `CheckResult` and `GeneralAnswer` (Pydantic, validate model output); `MANDATORY_DETAILS`, `missing_details`, `detail_status` (confirmed / in discussion / missing) |
| Knowledge | `backend/app/planning/knowledge.py` | `load_info`: loads the chosen Kulturraum topic files; tools `get_calendar` (over the fake calendar) and `read_document` (one topic file) |
| Nodes | `backend/app/planning/nodes.py` | The prompts and one function per node; routers `route_by_category` and `route_by_decision` |
| Graph | `backend/app/planning/graph.py` | `build_graph`: nodes, edges, retry policy, SQLite checkpointer |
| Model | `backend/app/llm.py` | `get_model`: the chat model through OpenRouter |
| Cases | `backend/app/planning/cases.py` | Start a case, answer a review, add a reply, add a later email to a case (`attach_email`); runs the graph in a background thread and records which nodes are running (`launch`, `case_view`) |
| Matching | `backend/app/planning/matching.py` | `find_related_case`: does a new email continue an open case? Two cheap hints (same sender, same subject) plus one model call; only a suggestion |
| Learned facts | `backend/knowledge/learned_information.md`, `temporary_information.md`; `planning/knowledge.py`, `add_learned_entry`, `list_temporary` | Facts the team confirmed: lasting ones, and ones with an end date (ignored after that day) |
| Emails | `backend/app/emails.py` | `load_emails`, `get_email`: the incoming emails, from the JSON file for now; `send_email`: stores a sent reply in `backend/data/sent_emails.json` (simulated sending) |
| Runner | `backend/app/run_case.py` | Terminal menu: pick an email, review the draft, add the organiser's answer |
| Data | `backend/sample_data/` | `fake_emails.json`, `fake_calendar.json` (invented); `kulturraum/` (real documents, one file per topic) |

How each node works: `classify_email`, `acknowledge`, `extract_event_details`,
`check_values`, `check_infrastructure`, the three drafters, `revise_draft` and
`check_reviewer_input` are one model call each; `check_calendar` and
`answer_general_request` are `create_agent` agents that call tools; `decide`,
`human_review`, `review_knowledge` and `send_reply` are plain Python.

**Two paths.** `classify_email` labels the conversation. A request to host an
event goes through the event checks. Anything else (a donation receipt, a
question about tickets or access, an offer to help) goes to
`answer_general_request`: an agent that always has the email handling guide,
reads the other documents it needs with `read_document`, may look at the
calendar, and writes a reply with notes for the volunteer. Its draft is
flagged as uncertain when a person should decide (money, commitments,
anything the documents do not answer). Both paths end in the same review.

**Event details with a status.** `extract_event_details` fills in the form
with short values and lists the values that are not settled yet. Code then
gives every detail a status: confirmed, in discussion or missing. A mandatory
detail that is missing or in discussion makes `decide` ask back.

**Sending.** After approval, `send_reply` stores the reply (recipient,
subject, date, text) in `backend/data/sent_emails.json` and adds it to the
conversation. Nothing leaves the computer yet. The first short reply is only
shown as a draft and is not part of the conversation.

**Learning from the review.** When a volunteer edits a draft or asks for a
rewrite, `check_reviewer_input` looks for facts about the Kulturraum in their
words: `new`, `temporary` (with an end date) or `conflict` (contradicts a
document, quoted). If it finds any, the graph pauses a second time in
`review_knowledge`, before the reply is sent or rewritten. Per fact the
volunteer chooses keep, update (change text or end date) or discard, or goes
back to the draft because their own input was wrong.

**Sources that disagree.** Each check lists disagreements between documents
in `CheckResult.conflicts`. The draft does not rely on either version, the
draft is flagged as uncertain, and the interface shows a warning.

**A new email that continues a case.** Before a volunteer starts an email as
a new case, `matching.find_related_case` suggests an open case it may belong
to, and the interface warns. If the check sees a new conversation, the
interface only offers to start; the list of open cases appears on demand.
Links are stored in `backend/data/email_links.json`.

## What exists today (block 3: API and web interface)

```
Browser: frontend (React, port 5173)
   |  asks /api/... about twice a second, sends the volunteer's actions
   v
backend/app/api.py (FastAPI, port 8000)
   |  planning/cases.py
   v
the graph, running in a background thread  -->  backend/data/cases.sqlite
```

A volunteer selects an email and starts the assistant by hand. The page has
three columns: the emails (left, whole height); a diagram of the graph in
which the running node is highlighted, and below it the conversation and the
draft (centre); the kind of request, the event details coloured by status,
the checks and the steps (right, whole height).

| Part | File | What it does |
|---|---|---|
| API | `backend/app/api.py` | One function per web address: list emails, read a case, start, review, review of facts (`/knowledge`), related case and attach, temporary facts, calendar events, reply, retry, reset, graph diagram. Addresses use the email id; an attached email leads to its case |
| Diagram | `backend/app/planning/graph.py`, `graph_diagram` | The graph as Mermaid text, taken from LangGraph, plus the two tools |
| Page | `frontend/src/App.jsx` | Keeps the data, refreshes it, lays out the page |
| API calls | `frontend/src/api.js` | Every call to the API in one place |
| Texts | `frontend/src/strings.js` | All interface texts in English and German |
| Parts of the page | `frontend/src/components/` | `EmailList`, `GraphDiagram`, `CasePanel`, `DraftReview`, `KnowledgeReview` (keep / update / discard facts), `RelatedCase` (add to a case or start new), `TemporaryInfo` (list of temporary facts), `CaseInfo` (kind of request, details, checks, warning when sources disagree), `CalendarPreview` (month view, opened from the calendar check) |

## Decisions

| Decision | Reason |
|---|---|
| Python backend managed with uv | Student's background; same tooling as before |
| Triage is one LLM call with structured output, not an agent | A classification needs no tools and no loop |
| Structured output through function calling | Supported by more models on OpenRouter than JSON-schema mode; shows the function-calling concept directly |
| Models through OpenRouter with `ChatOpenAI` and a custom base URL | Same setup as the course material; model name is a setting |
| One Postgres database (pgvector image) for everything | App data now; agent state, long-term memory and email embeddings later, in one service |
| Docker only for the database, for now | Backend and frontend run directly on the computer while developing |
| Plain SQL with psycopg, no ORM | One table; the SQL stays visible and easy to follow |
| Fake emails until the flows work | Real emails contain personal data and the repository is visible to reviewers |
| Email text is wrapped in `<email>` tags and declared untrusted in the prompt | First guard against prompt injection from incoming mail |
| The graph runs inside our own FastAPI server, not the LangGraph Agent Server | The backend also lists emails, stores drafts and talks to the database; one small server with app-specific endpoints is simpler than two. Persistence via a Postgres checkpointer |
| `langgraph.json` only as an optional development tool | Needed only for `langgraph dev` / LangGraph Studio (visual debugging), not to run the app |
| n8n considered and deferred | Could connect external services later; for now the integrations listed below are enough and avoid a second system |
| Code, prompts, comments and docs in English | Easier for the developer and the development tools; the language the model writes in is set separately in each prompt |
| Emails and documents are stored and searched in their original language, never translated | The models handle German and English natively; translation loses tone and detail (du/Sie, names, dates), and reviewers should see the organiser's own words |
| Drafts to organisers are written in the language of the organiser's latest email | Organisers get a reply in their own language |
| RAG with a multilingual embedding model; the search query is translated into the other language only if tests show missed matches | German and English texts share one vector space; translating one query is far cheaper than translating the whole collection |
| Kulturraum documents compiled into one English Markdown file per topic (`backend/knowledge/`), German official terms in brackets | Small focused files are easy to load as context now and to split into RAG chunks later. Each file names its sources and its audience (shareable with organisers, or staff only) |
| Each check reads only the topic files it needs (`VALUES_DOCS`, `CALENDAR_DOCS`, `INFRASTRUCTURE_DOCS` in `planning/nodes.py`) | Shorter prompts and fewer mix-ups than giving every check everything. The general path works differently: it always gets the internal email guide and fetches other files with a tool, because the kind of question is not known in advance |
| Real Kulturraum documents (`docs/Kulturraum_originals/`) and real emails (`docs/KR_emails/`) are gitignored; the topic files keep the names of the Kulturraum's public contacts and the team's public address (hallo@kulturraum-lindau.de), but no personal phone numbers | Personal data stays off the repository, which reviewers can see. The contacts' names and the team address are public anyway |
| `open_to_everyone` and `free_entry` default to True and are not mandatory details | Kulturraum rule: every event is open and free unless the organiser says otherwise, so the assistant never asks about it. A fee or a set donation goes to staff through the values check |
| What the team learns in practice goes into its own file, `learned_information.md`, not into the official topic files. One dated bullet per fact, with its source (`staff` or `email`) | Learned facts can be newer than the (sometimes old) official documents, but also wrong or ambiguous. Kept apart, they are easy to review, correct or remove, and the model can name which kind of source it used. If they disagree with an official document, the model says so in its notes for staff |
| Key codes and other access secrets are never stored in the knowledge files | They would end up in prompts and could leak into drafts. The key-box code is only in the gitignored originals folder |
| Interface in English and German; mock data about half German, half English | Development happens in English, but most real users (volunteers, organisers) will work in German |
| The agent's notes for staff (triage reason, check results, case summary) are always in English, with no language setting | All staff speak German and understand English; one fixed language keeps the prompts simple |
| A fixed graph decides the path; models only fill in the steps | The steps are known in advance, and every draft can be traced back to named checks. `decide` is plain rules: decline if the values check finds a problem, ask back if a mandatory detail is missing or a check is open, otherwise confirm |
| The model fills in an event details form; code decides what is missing | The list of mandatory details is fixed in `MANDATORY_DETAILS`, so "missing" never depends on the model's judgement, and the interface can show every field |
| A volunteer starts the assistant by hand for each email | The volunteer wants to watch the process. Automatic handling of new mail comes later |
| Triage is the first node of the graph, followed by a conditional edge | An email that is not an event request must not go through the event checks and the calendar. The label is in the state, so an edge can read it. The whole conversation is labelled again at every run, so a case can change path |
| Emails that are not event requests are answered by one agent with a document tool, not by a node per kind of request | The kinds are many and rare; the handling guide already says what each needs. The agent decides which documents to read, and a volunteer always reviews the result |
| The calendar check does not call the tool when no date or period is named | A lookup without a date tells nothing and misleads the volunteer watching the diagram |
| The model reports which detail values are not settled; code turns that into a status per detail | The volunteer sees at a glance what is confirmed, in discussion or missing, and a tentative date cannot lead to a confirmation |
| Sending is its own node (`send_reply`) and only stores the reply for now | One place to connect the real mailbox later. Until then no email can leave by accident |
| The first short reply is not stored in the conversation | It carries no information the later steps need |
| The graph runs in a background thread and the page asks for the case about twice a second | Simple to follow (like a Streamlit rerun), and a run survives a page reload. Live streaming to the browser was not needed for this |
| Which nodes are running is kept in memory, not in the case state | It describes the current run only. After a restart of the API the diagram shows just the waiting node |
| The diagram is generated from the graph itself | It cannot drift from the real graph. Only the two tools are added by hand, because they live inside agents |
| Frontend with React and Vite instead of Next.js | A single page that talks to our own API needs no server-side features, and there are fewer concepts to learn |
| The three checks run in parallel and write to separate state keys | Faster, and no two nodes write to the same key in one step. The `steps` trail uses a reducer because all three add to it |
| Conditional edge after `decide`, `Command` in `human_review` | The decision is in the state, so an edge can read it. The reviewer's answer only exists inside the node, so the node routes itself |
| The conversation is the `messages` list: organiser emails are human messages, sent replies are AI messages | Same pattern as a chat with memory; a follow-up email is a new run on the same `thread_id` |
| Case state is saved with the SQLite checkpointer for now | Persistent without Docker. Switching to the Postgres checkpointer later changes one line in `build_graph` |
| The local demo reads emails from the JSON file, not from Postgres | Runs without Docker. The database joins when the API is built |
| Whether an email continues a case is judged by a model, with sender and subject only as hints, and confirmed by a volunteer | Subjects change, different events share subjects, and one person may organise several similar events. A wrong link would mix two conversations |
| Matching runs before the graph, not as a node | The graph always works on one known case; choosing the case comes first |
| Email-to-case links in a small JSON file | Enough for the local demo; moves to Postgres with the rest |
| Facts in a volunteer's review input are checked before the reply is sent, with a second `interrupt()` | The volunteer may be wrong. A contradiction is shown while it can still be corrected, not after sending |
| Nothing is added to the knowledge files without a volunteer's click; the official topic files are never changed by the app | A wrong "lesson" would reach every later prompt |
| Temporary facts in their own file, one line each with an end date; `load_info` drops expired ones | "Only 10 chairs this week" is useful to other cases this week, and must not be believed next month. No clean-up needed |
| A temporary limit is not a conflict | It does not make the documents wrong; only a lasting contradiction needs a decision |
| `review_knowledge` has no retry policy | It writes to the knowledge files; a retry would write twice |

## Planned (agreed, not built)

- **Workflow, remaining:** automatic triage when an email arrives, the search
  over past emails as an extra check, modifications and cancellations of agreed events,
  flyer, calendar and WordPress entries after confirmation. Several cases can
  run in parallel; one case can only be worked on by one person at a time.
- **Control layer (middleware):** role-based permission to send (drafter,
  sender, admin), human approval before sending or publishing, spending limit,
  error handling.
- **Knowledge:** RAG over past emails and the Kulturraum's reference documents.
- **Interface, remaining:** filters in the email list, the communications flow (newsletter, newspaper), sign-in.
- **Integrations:** Hetzner mail (IMAP/SMTP, own tools); calendar, Drive,
  WordPress and Canva through MCP.
- **Hosting:** local for now; later the same Docker Compose file on a server.
