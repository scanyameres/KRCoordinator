# Architecture

Brief summary of the components, how they work together, and the major
decisions. Updated with every building block.

## Purpose

A coordination assistant for the Kulturraum. Volunteers use it to handle emails
from people who want to host an event: judge suitability, answer questions,
agree on a date, and prepare the event for publication. The assistant only
produces drafts; a human reviews everything before it is sent or published.

## What exists today (block 1)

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

## Planned (agreed, not built)

- **Workflow:** a LangGraph graph per case (one email conversation = one case =
  one thread), with `create_agent` agents inside the nodes that need tools.
  Several cases can run in parallel; one case can only be worked on by one
  person at a time.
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
