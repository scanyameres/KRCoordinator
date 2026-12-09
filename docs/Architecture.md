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
backend/            the application (Python, its own uv project and .venv)
  app/              the code; run with `uv run python -m app.<module>` from backend/
    planning/       the event-planning graph (block 2)
  sample_data/      invented emails, calendar and room information
  data/             local case database, created at run time, ignored by git
frontend/           the web interface (Node.js), not built yet
docs/               task description, architecture, task status
src/.../demos/      course exercises and experiments; not part of the application
docker-compose.yml  local Postgres, used by block 1 only for now
```

`backend/` next to `frontend/` is the usual layout for an app with a Python
server and a Node.js interface: each side has its own dependencies and tools.
The uv project in the repository root (with `src/`) is kept as a sandbox for
the course demos.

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
| Triage | `backend/app/triage.py` | One structured-output LLM call: `event_planning` or `other`, plus a reason |
| Runner | `backend/app/run_triage.py` | Labels all unlabelled emails and prints the result |

Block 1 needs Docker (Postgres). Block 2 does not.

## What exists today (block 2: event-planning graph)

A LangGraph graph that handles one event proposal (a "case") from the terminal,
with invented data and no Docker. Nothing is sent anywhere.

```
START -> acknowledge -+-> check_values ---------+
                      +-> check_calendar -------+-> decide -(conditional edge)-+-> draft_confirmation -+
                      +-> check_infrastructure -+                              +-> draft_questions ----+-> human_review -> END
                                                                               +-> draft_decline ------+     |   ^
                                                                                                             v   |
                                                                                                         revise_draft
```

One run of the graph handles one incoming email and stops at `human_review`.
When the organiser answers, the graph runs again on the same thread, and the
saved state gives it the whole conversation.

| Part | File | What it does |
|---|---|---|
| State | `backend/app/planning/state.py` | `CaseState` (TypedDict with two reducers) and `CheckResult` (Pydantic, validates model output) |
| Knowledge | `backend/app/planning/knowledge.py` | Loads the rules and room text; `get_calendar` tool over the fake calendar |
| Nodes | `backend/app/planning/nodes.py` | The prompts and one function per node; `route_by_decision` router |
| Graph | `backend/app/planning/graph.py` | `build_graph`: nodes, edges, retry policy, SQLite checkpointer |
| Model | `backend/app/llm.py` | `get_model`: the chat model through OpenRouter |
| Runner | `backend/app/run_case.py` | Terminal menu: pick an email, review the draft, add the organiser's answer |
| Fake data | `backend/sample_data/` | `fake_emails.json`, `fake_calendar.json`, `kulturraum_info.md` |

How each node works: `acknowledge`, `check_values`, `check_infrastructure`,
the three drafters and `revise_draft` are one model call each;
`check_calendar` is a `create_agent` agent that calls the calendar tool;
`decide` and `human_review` are plain Python.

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
| Interface in English and German; mock data about half German, half English | Development happens in English, but most real users (volunteers, organisers) will work in German |
| The agent's notes for staff (triage reason, check results, case summary) are always in English, with no language setting | All staff speak German and understand English; one fixed language keeps the prompts simple |
| A fixed graph decides the path; models only fill in the steps | The steps are known in advance, and every draft can be traced back to named checks. `decide` is plain rules: decline if the values check finds a problem, ask back if anything is open, otherwise confirm |
| The three checks run in parallel and write to separate state keys | Faster, and no two nodes write to the same key in one step. The `steps` trail uses a reducer because all three add to it |
| Conditional edge after `decide`, `Command` in `human_review` | The decision is in the state, so an edge can read it. The reviewer's answer only exists inside the node, so the node routes itself |
| The conversation is the `messages` list: organiser emails are human messages, approved replies are AI messages | Same pattern as a chat with memory; a follow-up email is a new run on the same `thread_id` |
| Case state is saved with the SQLite checkpointer for now | Persistent without Docker. Switching to the Postgres checkpointer later changes one line in `build_graph` |
| The local demo reads emails from the JSON file, not from Postgres | Runs without Docker. The database joins when the API is built |

## Planned (agreed, not built)

- **Workflow, remaining:** triage in front of the graph, the search over past
  emails as an extra check, modifications and cancellations of agreed events,
  flyer, calendar and WordPress entries after confirmation. Several cases can
  run in parallel; one case can only be worked on by one person at a time.
- **Control layer (middleware):** role-based permission to send (drafter,
  sender, admin), human approval before sending or publishing, spending limit,
  error handling.
- **Knowledge:** RAG over past emails and the Kulturraum's reference documents.
- **API and frontend:** FastAPI, and a Next.js app with three panes: case list
  with filters (left), conversation and agent steps (centre), draft and case
  information (right). English and German from the start.
- **Integrations:** Hetzner mail (IMAP/SMTP, own tools); calendar, Drive,
  WordPress and Canva through MCP.
- **Hosting:** local for now; later the same Docker Compose file on a server.
