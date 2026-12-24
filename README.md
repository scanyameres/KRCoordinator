# KRCoordinator

Coordination assistant for the Kulturraum, a volunteer-run cultural space in Lindau.
It helps volunteers answer the emails that arrive, above all event proposals.

- Help for users, in three levels of detail (two one-minute films, four one-page overviews, the user guide with screenshots): open [docs/user/index.html](docs/user/index.html) in a browser, or press **Help** in the running app. On GitHub: [docs/user/README.md](docs/user/README.md)
- The same in plain text: [docs/user/Pitch.md](docs/user/Pitch.md) (one page), [docs/user/Overview.md](docs/user/Overview.md), [docs/user/UserGuide.md](docs/user/UserGuide.md) (all examples)
- What it should do: [docs/Requirements.md](docs/Requirements.md)
- What the project is and how it is built: [docs/Architecture.md](docs/Architecture.md)
- Status of the course tasks: [docs/TASKS.md](docs/TASKS.md)

## Current state

- **Block 1, triage:** one LLM call labels each email with its kind of request
  (`event_planning`, `financing`, `participation`, ...). It is the first node of
  the graph (the earlier stand-alone version with a Postgres database was removed).
- **Block 2, the graph:** a LangGraph graph works on one email. It first labels it
  (the triage). For an event request it collects the event details, checks
  the rules, the calendar and the room, and drafts a reply; any other email is
  answered from the Kulturraum documents. A volunteer reviews every draft before
  it is "sent".
- **Block 3, web interface:** select an email, start the assistant, watch the
  graph work, and review the draft in the browser.

The emails are invented, or read from a real Hetzner mailbox (see "Real
mailbox" below). The calendar is a local file with real Kulturraum events,
or a Google calendar (see "Google calendar" below); the Kulturraum documents are real
(without personal phone numbers), and nothing is really sent: a sent reply is
only stored in `backend/data/sent_emails.json`. Nothing needs Docker.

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

4. Create a user for the sign-in, from the `backend` folder. It asks for the
   password; the same command later gives the user a new one:

   ```
   uv run python -m app.auth NAME
   ```

   Users are kept in `backend/data/users.json` (ignored by git, password
   hashes only). To remove a user, delete their entry there.

## Real mailbox (optional)

By default the app shows the invented emails. To use a Hetzner mailbox instead:

1. In `.env` (repository root, next to `.env.example`; ignored by git), set:

   ```
   MAIL_SOURCE=imap
   MAIL_HOST=mail.your-server.de
   MAIL_USER=the full email address
   MAIL_PASSWORD=the mailbox password from konsoleH
   ```

2. Check the connection, from the `backend` folder. This only reads and
   changes nothing in the mailbox:

   ```
   uv run python -m app.mail_probe
   ```

3. Start the app as below. The first time, it copies the newest 100 emails
   into `backend/data/inbox.json`. To fetch emails that arrived since:

   ```
   uv run python -m app.fetch_mail
   ```

Opening an email in the app, or starting the assistant on it, marks it as
read in the webmail; "Start over" marks it unread again. Emails read in the
webmail show as read in the app after the inbox is copied again. Set `MAIL_SOURCE=sample` to go back to the
invented emails.

## Google calendar (optional)

By default the calendar is the local file `backend/data/calendar.json`. To use
a Google calendar instead:

1. In Google Calendar, create a calendar (e.g. "Kulturraum Test").
2. In the Google Cloud console (console.cloud.google.com): create a project,
   enable the Google Calendar API, create a service account and download a
   JSON key for it. Save the key as `backend/data/google-service-account.json`
   (ignored by git; it is a secret).
3. Share the calendar with the service account's email address, with "Make
   changes to events".
4. In `.env`, set:

   ```
   CALENDAR_SOURCE=google
   GOOGLE_CALENDAR_ID=the Calendar ID from "Integrate calendar"
   ```

5. Copy the local events into it once, from the `backend` folder. The first
   command only shows what it would copy; events already there are skipped:

   ```
   uv run python -m app.import_calendar
   uv run python -m app.import_calendar --apply
   ```

Changes made directly in Google Calendar show up in the app after at most 30
seconds. Set `CALENDAR_SOURCE=local` to go back to the local file.

## Search over past emails (optional)

The check "Past emails" searches the Kulturraum's real past conversations for
similar events, problems that came up, and an earlier reply to build on. The
conversations are real (anonymised) emails, so they are not in git: the app
expects them in `docs/KR_emails/threads.json` (another place can be set as
`PAST_EMAILS_FILE` in `.env`).

Build the search index once, from the `backend` folder (costs a few cents of
embeddings through OpenRouter):

```
uv run python -m app.build_past_emails
```

It is saved to `backend/data/past_emails_index.json` (ignored by git). Build
it again when the conversations or the embedding model (admin page) change.
Without the index the check is skipped and everything else works as before.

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

Then open <http://localhost:5173> and sign in. A fuller walk-through with examples is in
[docs/user/UserGuide.md](docs/user/UserGuide.md).

1. Select an email on the left and press "Let the assistant work on it".
2. Watch the diagram at the top of the middle column ("Enlarge" shows it
   bigger): the running step is amber, finished steps are green, and the
   review step turns red when it waits for you.
3. On the right, the kind of request appears. For an event request the event
   details fill in: green is confirmed, orange is still in discussion, red is
   missing. "Show calendar" at the calendar check opens a small calendar.
4. Review the draft in the middle: send it (changed or unchanged), ask for
   a rewrite, or reject it.
5. After sending, type the organiser's answer into the box to continue the case.

Things to try: the user guide walks through all twelve sample emails
([docs/user/UserGuide.md](docs/user/UserGuide.md), "Examples"): date clashes,
follow-ups from a new address, a decline, general questions, an ignored
shipping notice, and moving an event in the calendar.

"Start over" next to the subject forgets the case. EN / DE at the top right
switches the language of the interface. <http://localhost:8000/docs> lists
everything the API offers (sign in to the app first to try the addresses out).

## Block 2 in the terminal: work on an event proposal

The same graph without the browser. Run from the `backend` folder:

```
uv run python -m app.run_case
```

Choose one of the fake emails. The assistant sends a first short reply if the answer will take a while (simulated),
runs its checks and shows you a draft answer. Then you decide:

| Key | What happens |
|---|---|
| `a` | Approve the draft. It is "sent" (stored) and joins the conversation as the Kulturraum's reply. |
| `e` | Replace the draft with your own text. |
| `r` | Tell the assistant what to change; it rewrites the draft and asks again. |
| `j` | Reject the draft. The case is marked as handled by a volunteer. |
| `l` | Decide later. The case stays "waiting for review", also after a restart. |

Choose a case with a sent reply again to type the organiser's answer. The assistant
then checks the proposal again with the whole conversation in view.

Things to try:

- Email 1 (reading): approve, then answer as the organiser with
  "Thursday 21 January, 19:00 to 21:00, about 25 people". The next draft
  confirms the event and announces the two documents. (Without the number,
  her "20 to 30 guests" is more than 25 seated, so staff are asked first.)
- Email 5 (private birthday party): the draft declines, because events must be public.
- Leave a case with `l`, quit with `q`, start again: the case is still there.

To see the graph as a diagram, paste the output of this command into <https://mermaid.live>:

```
uv run python -m app.run_case --graph
```

Cases are saved in `backend/data/cases.sqlite`. Delete that file to start over.
The temporary information (facts kept during reviews, shared by all cases) is
in `backend/data/memory.sqlite`, a LangGraph store.
The Kulturraum's documents (rules, values, room, equipment), one file per topic,
are in `backend/knowledge/`; the invented emails and calendar are
in `backend/sample_data/`.
