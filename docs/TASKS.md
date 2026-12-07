# Tasks

Status of the core and optional tasks from [135.md](135.md).
Legend: ✅ done · 🟡 partly done · ⬜ not started

## Task requirements

1. 🟡 **Agent Purpose**
   - Done: purpose, usefulness and target users described in `docs/Architecture.md` ("Purpose") and `CLAUDE.md` ("Functionality").
   - Missing: a short user-facing version in the final documentation.
2. 🟡 **Core Functionality**
   - Done: email triage (`backend/app/triage.py`, `classify_email`), run from the terminal (`backend/app/run_triage.py`, `main`).
   - Missing: the event-planning flow (acknowledge, assess suitability, answer questions, draft a reply, human review), user interactions.
3. ⬜ **User Interface**
   - Missing: everything. Planned as a three-pane Next.js app.
4. 🟡 **Technical Implementation**
   - Done: readable errors for a missing key (`triage.py`, `build_triage_model`) and an unreachable database (`db.py`, `connect`); one failing email does not stop the others (`run_triage.py`, `main`).
   - Missing: the agent itself, error handling around tools, real-world email input.
5. 🟡 **Documentation**
   - Done: how to run block 1 (`README.md`); components and decisions (`docs/Architecture.md`).
   - Missing: usage guide and example use cases for the finished app.

## Optional tasks

### Easy

1. ⬜ **LLM critique of the solution** (usability, security, prompt engineering)
   - Missing: everything.
2. ⬜ **Agent personality**
   - Missing: everything.
3. ⬜ **User can choose from a list of LLMs**
   - Groundwork: the model is a setting (`TRIAGE_MODEL` in `.env`, read in `backend/app/config.py`), but not selectable by the user.
   - Missing: a choice in the interface.
4. ⬜ **Model settings as sliders/fields** (temperature, max tokens, ...)
   - Missing: everything.
5. ⬜ **Interactive help feature**
   - Missing: everything.

### Medium

1. ⬜ **Token usage and costs**
   - Missing: everything. Planned as middleware together with the spending limit.
2. ⬜ **Long-term or short-term memory**
   - Missing: everything. Planned: agent state saved per case in Postgres.
3. ⬜ **One more function tool calling an external API**
   - Missing: everything. Candidates: calendar, WordPress.
4. ⬜ **User authentication and personalisation**
   - Missing: everything. Planned roles: drafter, sender, admin.
5. ⬜ **Feedback loop with response ratings**
   - Missing: everything.
6. ⬜ **Five tools, UI to enable/disable them, plugin system**
   - Missing: everything.
7. ⬜ **Multi-model support**
   - Groundwork: any OpenRouter model can be set in `.env`.
   - Missing: selection per user or per step.
8. 🟡 **Security guard; developer settings separate from user experience**
   - Done: email text is passed as untrusted content in `<email>` tags (`backend/app/triage.py`, `SYSTEM_PROMPT` and `classify_email`); model and keys live in `.env`, away from users.
   - Missing: a guard in the agent flow (permission middleware, approval before sending).

### Hard

1. ⬜ **Agentic RAG**
   - Missing: everything. Planned: retrieval over past emails and reference documents.
2. ⬜ **LLM observability** (LangSmith, Langfuse, ...)
   - Missing: everything.
3. ⬜ **Evaluation report** (Ragas or DeepEval)
   - Missing: everything.
4. ⬜ **Agent that learns from user feedback**
   - Missing: everything.
5. ⬜ **Integration with external data sources**
   - Missing: everything. Planned: Hetzner mail, calendar, Drive.
