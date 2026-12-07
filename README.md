# KRCoordinator

Coordination assistant for the Kulturraum, a volunteer-run cultural space in Lindau.
It helps volunteers handle event proposals that arrive by email.

- What the project is and how it is built: [docs/Architecture.md](docs/Architecture.md)
- Status of the course tasks: [docs/TASKS.md](docs/TASKS.md)

## Current state: block 1, triage

Five fake emails are stored in a Postgres database, and one LLM call labels each
of them as `event_planning` or `other`. There is no user interface yet.

## Run it

You need [Docker Desktop](https://www.docker.com/products/docker-desktop/) (running),
[uv](https://docs.astral.sh/uv/) and an OpenRouter key.

1. Copy `.env.example` to `.env` and put your OpenRouter key in it.
2. Start the database, from the repository root:

   ```
   docker compose up -d
   ```

3. Install the Python packages and load the fake emails:

   ```
   cd backend
   uv sync
   uv run python -m app.seed
   ```

4. Label the emails:

   ```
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
