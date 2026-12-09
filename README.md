# KRCoordinator

Coordination assistant for the Kulturraum, a volunteer-run cultural space in Lindau.
It helps volunteers handle event proposals that arrive by email.

- What it should do: [docs/Requirements.md](docs/Requirements.md)
- What the project is and how it is built: [docs/Architecture.md](docs/Architecture.md)
- Status of the course tasks: [docs/TASKS.md](docs/TASKS.md)

## Current state

- **Block 1, triage:** one LLM call labels each stored email as `event_planning` or `other`. Needs Docker.
- **Block 2, event planning:** a LangGraph graph works on one proposal: it collects
  the event details, checks the rules, the calendar and the room, drafts a reply
  and waits for a volunteer to approve it.
- **Block 3, web interface:** select an email, start the assistant, watch the
  graph work, and review the draft in the browser.

Emails and calendar are invented, the Kulturraum documents are real (without
personal phone numbers), and nothing is sent anywhere. Blocks 2 and 3 run without Docker.

## Setup

You need [uv](https://docs.astral.sh/uv/), [Node.js](https://nodejs.org/) and an OpenRouter key.

1. Copy `.env.example` to `.env` and put your OpenRouter key in it. (A Windows
   environment variable named `OPENROUTER_API_KEY` works too.)
2. Install the Python packages:

   ```
   cd backend
   uv sync
   ```

3. Install the packages of the interface:

   ```
   cd frontend
   npm install
   ```

## Block 3: the web interface

The quick way on Windows: double-click `start.bat` in the repository folder.
It opens two windows (the API and the interface) and then the page in the
browser. Close the two windows to stop.

By hand, two programs run at the same time, each in its own terminal.

Terminal 1, the API (Python), in the `backend` folder:

```
uv run uvicorn app.api:app --reload
```

Terminal 2, the interface (Node.js), in the `frontend` folder:

```
npm run dev
```

Then open <http://localhost:5173>.

1. Select an email on the left and press "Let the assistant work on it".
2. Watch the diagram at the top: the running step is yellow, finished steps
   are green, and the review step turns blue when it waits for you.
3. On the right, the event details fill in. Mandatory details the organiser
   has not given are marked "missing".
4. Review the draft in the middle: approve it (changed or unchanged), ask for
   a rewrite, or reject it.
5. After approving, type the organiser's answer into the box to continue the case.

"Start over" next to the subject forgets the case. EN / DE at the top right
switches the language of the interface. <http://localhost:8000/docs> lists
everything the API offers.

## Block 2 in the terminal: work on an event proposal

The same graph without the browser. Run from the `backend` folder:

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
The Kulturraum's documents (rules, values, room, equipment), one file per topic,
are in `backend/knowledge/`; the invented emails and calendar are
in `backend/sample_data/`.

## Block 1: label the emails

Run from the `backend` folder. This block also needs [Docker Desktop](https://www.docker.com/products/docker-desktop/) (running).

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
