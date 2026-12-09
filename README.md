# KRCoordinator

Coordination assistant for the Kulturraum, a volunteer-run cultural space in Lindau.
It helps volunteers handle event proposals that arrive by email.

- What the project is and how it is built: [docs/Architecture.md](docs/Architecture.md)
- Status of the course tasks: [docs/TASKS.md](docs/TASKS.md)

## Current state

- **Block 1, triage:** one LLM call labels each stored email as `event_planning` or `other`. Needs Docker.
- **Block 2, event planning:** a LangGraph graph works on one proposal: it checks
  the rules, the calendar and the room, drafts a reply and waits for a volunteer
  to approve it. Runs in the terminal without Docker.

All data is invented and nothing is sent anywhere. There is no web interface yet.

## Setup

You need [uv](https://docs.astral.sh/uv/) and an OpenRouter key.

1. Copy `.env.example` to `.env` and put your OpenRouter key in it. (A Windows
   environment variable named `OPENROUTER_API_KEY` works too.)
2. Install the Python packages:

   ```
   cd backend
   uv sync
   ```

All commands below are run from the `backend` folder.

## Block 2: work on an event proposal

```
uv run python -m app.run_case
```

Choose one of the five fake emails. The assistant drafts a first short reply,
runs its three checks and shows you a draft answer. Then you decide:

| Key | What happens |
|---|---|
| `a` | Approve the draft. It joins the conversation as the Kulturraum's reply. |
| `e` | Replace the draft with your own text. |
| `r` | Tell the assistant what to change; it rewrites the draft and asks again. |
| `j` | Reject the draft. The case is marked as handled by a volunteer. |
| `l` | Decide later. The case stays "waiting for review", also after a restart. |

Choose an approved case again to type the organiser's answer. The assistant
then checks the proposal again with the whole conversation in view.

Things to try:

- Email 1 (reading): approve, then answer as the organiser with
  "Thursday 14 January, 19:00 to 21:00". The next draft confirms the event and
  announces the two documents.
- Email 5 (private birthday party): the draft declines, because events must be public.
- Leave a case with `l`, quit with `q`, start again: the case is still there.

To see the graph as a diagram, paste the output of this command into <https://mermaid.live>:

```
uv run python -m app.run_case --graph
```

Cases are saved in `backend/data/cases.sqlite`. Delete that file to start over.
The invented rules, room details and calendar are in `backend/sample_data/`.

## Block 1: label the emails

This block also needs [Docker Desktop](https://www.docker.com/products/docker-desktop/) (running).

1. Start the database, from the repository root:

   ```
   docker compose up -d
   ```

2. Load the fake emails, then label them:

   ```
   uv run python -m app.seed
   uv run python -m app.run_triage
   ```

   Each email is printed with its label and a one-sentence reason. Emails that
   already have a label are skipped; add `--redo` to label all of them again,
   for example after changing the prompt in `backend/app/triage.py`.

To look at the stored data directly:

```
docker compose exec db psql -U krc -c "SELECT id, subject, category FROM emails"
```

To stop the database use `docker compose down`. The data is kept; add `-v` to delete it.
