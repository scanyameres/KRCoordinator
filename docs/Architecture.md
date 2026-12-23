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
  data/             local case database, long-term memory (memory.sqlite),
                    email links, sent replies, the calendar, the emails copied
                    from the mailbox and the search index of past emails,
                    created at run time, ignored by git
frontend/           the web interface (Node.js: React + Vite), block 3
  src/              App.jsx (the page), api.js (calls to the API), strings.js
                    (texts in English and German), components/ (parts of the page)
docs/               requirements, task description, architecture, task status
  user/             for the users: Pitch.md (one page), Overview.md (the
                    functions in short), UserGuide.md (how to use it, examples)
start.bat           double-click to start the API and the interface and open the browser;
                    first stops an earlier copy, so double-clicking again restarts
stop-running-app.ps1  used by start.bat: stops only this folder's API (port 8000) and
                    interface (port 5173), never windows picked by their title
```

`backend/` next to `frontend/` is the usual layout for an app with a Python
server and a Node.js interface: each side has its own dependencies and tools.
There is one Python environment only, in `backend/`; the course demos use it
too (`uv run python demos/<file>.py`).

## What exists today (block 1: triage)

| Part | File | What it does |
|---|---|---|
| Configuration | `backend/app/config.py` | Reads `.env`: OpenRouter key, mailbox login; paths of the data files |
| Triage | `backend/app/triage.py` | One structured-output LLM call: the kind of request (`event_planning`, `participation`, `accessibility`, `equipment`, `financing`, `flyer`, `other`), plus a reason. The first node of the graph (block 2) |

An earlier stand-alone version (a Postgres database in Docker, `seed.py`,
`run_triage.py`) was removed on 2026-12-22: the app never used it. Docker
comes back as a whole-app image when the app is hosted.

## What exists today (block 2: event-planning graph)

A LangGraph graph that handles one email conversation (a "case"), with
invented data. Sending is simulated.

Every box below is a node. Plain code (edges and routers) decides which node
comes next.

```
 START
   │
 classify_email
   │
 auto_response
   │
   ├── not an event, or event already confirmed ──► answer_general_request ★ ──┐
   │                                                                           │
   ▼                                                                           │
 extract_event_details                                                         │
   │                                                                           │
   ├──► check_values ─────────┐                                                │
   ├──► check_calendar ★ ─────┤                                                │
   ├──► check_infrastructure ─┤  (in parallel)                                 │
   └──► check_past_emails ★ ──┘                                                │
                              │                                                │
                            decide                                             │
                              │                                                │
        ┌─────────────────────┼──────────────────┐                             │
        ▼                     ▼                  ▼                             │
 draft_confirmation    draft_questions    draft_decline                        │
        └─────────────────────┼──────────────────┘                             │
                              ▼                                                │
                        human_review ⏸ ◄───────────────────────────────────────┘
                              │
        ┌─────────────────────┼─────────────────────────┐
     reject                approve               edit / ask for rewrite
        │                     │                         │
       END                    │                check_reviewer_input
                              │                   │              │
                              │            nothing found     facts found
                              │                   │              │
                              │                   │      review_knowledge ⏸
                              │                   │              │
                              │                   └──────┬───────┘
                              │                          │
                              │          ┌───────────────┴────────────┐
                              │        edit                      ask for rewrite
                              │          │                            │
                              ▼          │                     revise_draft ★
                          send_reply ◄───┘                            │
                              │                          back to human_review ⏸
               ┌──────────────┴─────────────┐
       a confirmation                 any other reply
               │                            │
        add_to_calendar ──► END            END

 ★ = an agent: this node has tools (see "Nodes and tools" below)
 ⏸ = the graph pauses here and waits for a volunteer
```

One arrow is left out to keep the drawing readable: from `review_knowledge`
the volunteer can also go straight back to `human_review` ("I was mistaken").

One run of the graph handles one incoming email and pauses at `human_review`.
When the organiser answers, the graph runs again on the same thread, and the
saved state gives it the whole conversation.

### Nodes and tools

The tools are not nodes, and the graph does not know they exist. A tool lives
inside one node. Only the four ★ nodes have any:

```
 check_calendar ★       check_past_emails ★      answer_general_request ★     revise_draft ★
 ┌─────────────────┐    ┌────────────────────┐   ┌──────────────────────┐    ┌───────────────────┐
 │  model          │    │  model             │   │  model               │    │  model            │
 │    ⇅  (loop)    │    │    ⇅  (loop)       │   │    ⇅  (loop)         │    │    ⇅  (loop)      │
 │  get_calendar   │    │ search_past_emails │   │  read_document       │    │  get_calendar     │
 │                 │    │                    │   │  get_calendar        │    │  change_calendar  │
 │                 │    │                    │   │  search_past_emails  │    │                   │
 └─────────────────┘    └────────────────────┘   └──────────────────────┘    └───────────────────┘
```

From the outside each of these is one node: the state goes in, an update
comes out. Inside, the model runs a small loop: it may call a tool, read the
result, call again, and then give its final answer. The outer graph only sees
that final answer. (`check_past_emails` starts its agent only when plain code
found a similar past email; see "Past emails (RAG)" below.)

| | Node | Tool |
|---|---|---|
| Who decides that it runs | Our code: the edges and routers | The model, while it works inside a node |
| When | Always, if the path leads there | Only if the model needs it: maybe never, maybe three times |
| What it receives | The whole case state | Only the arguments the model writes (e.g. two dates) |
| What it returns | An update to the case state | A text, back to the model only |
| Visible in the graph | Yes | No; the diagram in the interface adds the tools by hand |

Some nodes and tools have similar names because they touch the same thing,
but they are different in kind:

- `check_calendar` (node) is a step of the process: "judge whether the room
  is free for this request". It always runs for an event request.
  `get_calendar` (tool) is an ability: "show the calendar between two dates".
  The model inside `check_calendar` uses it, and so can the models inside two
  other nodes.
- `add_to_calendar` (node) has no model: plain code that always runs after a
  sent confirmation. `change_calendar` (tool) is used by the model in
  `revise_draft`, and only when the volunteer's change request asks for it.

Both members of each pair end up in the same functions of
`backend/app/calendar_store.py`; that shared code is why they feel alike.

**Where the volunteer's input fits.** It never reaches a model directly. At a
⏸ the graph stops; the button pressed or the text typed becomes the answer
that lets the node continue, and plain code routes on it. Only a request for
a rewrite reaches a model, as part of the prompt of `revise_draft`. That is
the one place where a volunteer's words can lead to a tool call.

| Part | File | What it does |
|---|---|---|
| State | `backend/app/planning/state.py` | `CaseState` (TypedDict with two reducers); `EventDetails`, `CheckResult`, `PastEmailsCheck` and `GeneralAnswer` (Pydantic, validate model output); `missing_details`, `detail_status` (confirmed / in discussion / missing) |
| Knowledge | `backend/app/planning/knowledge.py` | `load_info`: loads the chosen Kulturraum topic files (and the temporary facts from the long-term memory, as the document "temporary_information"); tools `get_calendar`, `change_calendar` (add / update / delete an event) and `read_document` (one topic file); `calendar_change_preview`, `describe_calendar_change` (what a proposed calendar change would do, for its approval) |
| Long-term memory | `backend/app/planning/memory.py` | The facts volunteers kept during reviews, shared by all cases, in a LangGraph `SqliteStore` (`backend/data/memory.sqlite`, namespace `("kulturraum", "temporary_facts")`): `get_store`, `list_facts`, `add_fact` (a fact kept in a review), `save_facts` (the list edited in the interface), `facts_document` (the text for the prompts, without expired facts). The store is attached to the graph (`compile(store=...)`) |
| Past emails (RAG) | `backend/app/planning/past_emails.py`, `backend/app/build_past_emails.py` | Search over the Kulturraum's real past conversations (`docs/KR_emails/threads.json`, anonymised, not in git). `build_index`: one LangChain `Document` per email, embedded with the embedding model (OpenRouter) into an `InMemoryVectorStore`, saved to `backend/data/past_emails_index.json` (not in git); run `uv run python -m app.build_past_emails`. `search`: the best emails, grouped into their conversations; tool `search_past_emails` (query, optional sender) returns those conversations in full; `reply_text`: the exact text of one earlier reply |
| Calendar | `backend/app/calendar_store.py`, `backend/app/google_calendar.py`, `backend/app/import_calendar.py` | The calendar, in one of two places (`CALENDAR_SOURCE` in `.env`): the local file `backend/data/calendar.json` (copied from the sample calendar on first use) or a Google calendar. `calendar_store` keeps the same functions for both (`load_events`, `save_events`, `add_event`, `update_event`, `delete_event`, `events_of_case`, `forget_case_events`) on top of four operations of the source (list, insert, replace, remove); with Google the events are cached for 30 seconds. `google_calendar` signs in with a service account (key in `backend/data/`, not in git) and translates between Google's event format and ours: time zone Europe/Berlin, an end before the start means the next day, an all-day event blocks 00:00–23:59, the case id is a private extended property of the event. `import_calendar` copies the local events into the Google calendar once, skipping those already there |
| Nodes | `backend/app/planning/nodes.py` | One function per node (prompts come from the settings); routers `route_by_category`, `route_by_decision` and `route_after_sending`; `agent_limit` (step limit of the three agents) |
| Settings | `backend/app/settings.py` | The one place for everything that can be tuned. At the top, fixed in code: which documents each step reads (`VALUES_DOCS` etc.) and `MANDATORY_DETAILS`. Then `SETTINGS`, editable on the admin page: every prompt, the two models and the embedding model, limits (attempts per step, agent step limit, days per calendar lookup, characters per message when matching, emails copied from the mailbox, past conversations per search) and the thresholds (confidence, similarity for the past-emails check), each with default, label and explanation. `get`, `prompt` (fills in the placeholders), `all_settings`, `save` (checks ranges and placeholders). Changes from the admin page are stored in `backend/data/settings.json` (only values that differ from the default) |
| Backend details | `backend/app/admin.py` | Read-only, for the admin page (`GET /api/system`): `NODES` (per graph node: kind, settings and prompts it uses, documents in its prompt, tools; kept by hand in step with `planning/nodes.py`, a wrong setting name fails at start-up) and `system_status` (OpenRouter key set, models, data files with their counts) |
| Graph | `backend/app/planning/graph.py` | `build_graph`: nodes, edges, retry policy, SQLite checkpointer (short-term memory, per case) and the store (long-term memory, shared) |
| Model | `backend/app/llm.py` | `get_model`: the agent model chosen in the settings, through OpenRouter |
| Cases | `backend/app/planning/cases.py` | Start a case, answer a review, add a reply, add a later email to a case (`attach_email`); runs the graph in a background thread and records which nodes are running (`launch`, `case_view`) |
| Matching | `backend/app/planning/matching.py` | `find_related_case`: does a new email continue an open case? First the reply headers (`case_from_headers`: an email written with "Reply" names the emails it answers; certain, no model); otherwise two cheap hints (same sender, same subject) plus one model call; only a suggestion |
| Learned and staff facts | `backend/knowledge/learned_information.md` (edited by hand only); the long-term memory (`planning/memory.py`, written by the app) | Lasting facts the team curated by hand; facts kept in reviews, with an optional end date (ignored after that day, or kept until removed) |
| Emails | `backend/app/emails.py` | `load_emails`, `get_email`: the incoming emails, from the invented ones or the real mailbox (`MAIL_SOURCE` in `.env`); `refresh_inbox`: copies the mailbox into `backend/data/inbox.json`; `mark_read`: read/unread, stored in the webmail (real mailbox) or `backend/data/sample_read.json` (sample emails); `send_email`: stores a sent reply in `backend/data/sent_emails.json` (simulated sending) |
| Mailbox | `backend/app/mailbox.py` | The Hetzner mailbox over IMAP, with `imap-tools`: `connect`, `fetch_inbox` (newest 100, without marking them read), `to_email`, `set_read` |
| Mail scripts | `backend/app/mail_probe.py`, `backend/app/fetch_mail.py` | `mail_probe`: prints what the server supports, the folders, whether own labels are possible, and every Inbox email with its flags; changes nothing. `fetch_mail`: copies the newest emails into the app again |
| Runner | `backend/app/run_case.py` | Terminal menu: pick an email, review the draft, add the organiser's answer |
| Data | `backend/sample_data/` | `fake_emails.json` (invented), `sample_calendar.json` (real Kulturraum events Dec 2026 – Feb 2027, copied once from the public Google calendar, not synced; its address is `CALENDAR_ICAL_URL` in `backend/app/config.py`); `kulturraum/` (real documents, one file per topic) |

How each node works: `classify_email`, `auto_response`, `extract_event_details`,
`check_values`, `check_infrastructure`, the three drafters and
`check_reviewer_input` are one model call each; `check_calendar`,
`check_past_emails`, `answer_general_request` and `revise_draft` are
`create_agent` agents that call tools; `decide`, `human_review`, `review_knowledge`, `send_reply` and
`add_to_calendar` are plain Python.

**Two paths.** `classify_email` labels the conversation. A request to host an
event goes through the event checks. Anything else (a donation receipt, a
question about tickets or access, an offer to help) goes to
`answer_general_request`: an agent that always has the email handling guide,
reads the other documents it needs with `read_document`, may look at the
calendar, may look up how the team answered similar emails before
(`search_past_emails`), and writes a reply with notes for the volunteer. Its draft is
flagged as uncertain when a person should decide (money, commitments,
anything the documents do not answer). Both paths end in the same review.

**Event details with a status.** `extract_event_details` fills in the form
with short values and lists the values that are not settled yet. Code then
gives every detail a status: confirmed, in discussion or missing. A mandatory
detail that is missing or in discussion makes `decide` ask back. When the
draft asks back, `case_view` marks the missing details as "asked", and the
interface shows "missing – asked in draft" (still red). A check can rule
out a proposed detail (`CheckResult.rejected_details`, e.g. the calendar
check names `date` when the day is taken); `rejected_details` in `nodes.py`
collects them, the detail gets the status "rejected" (red, "doesn't work"),
`decide` asks back and the drafter is told what does not work.
The drafters also get the list of agreed details ("never ask to confirm
them again", `agreed_text` in `nodes.py`), so a reply does not ask the
organiser to repeat what they already said. Whether a date clashes with the
calendar is worked out by plain code (`clashes_text`, `overlaps`) and given
to the calendar check, which only uses its tool to find free alternatives.

**Overall event status.** Next to where the conversation stands
(`case_status`), every case has the status of its event (`event_status` in
`cases.py`): "confirmed" once it is in the calendar, or "confirmed by staff"
when a volunteer's "confirm it" decided it (`decided_by` = "staff", set by
`decide`). It is read from the calendar, so it stays when the organiser writes
again, and goes away if the entries are deleted. Shown as a green label in the
email list and at the top of the case (`StatusLabel.jsx`).

**Sending.** After approval, `send_reply` stores the reply (recipient,
subject, date, text) in `backend/data/sent_emails.json` and adds it to the
conversation. Nothing leaves the computer yet.

**First short reply.** The only email sent without review. The triage call
also answers whether the reply will take the team some days (`needs_time` in
`TriageResult`): only when a person has to decide or act first (an event
request, money, an offer to volunteer, a complaint). A question the documents
answer (room, equipment, accessibility, opening hours, taking part, flyers)
gets no first reply, because the drafted answer is the first reply.
`classify_email` turns that into `first_reply_needed` (true
only if no first reply was sent in this case before). `auto_response` then
writes the reply and stores it with `send_email`, or does nothing. The
interface shows it as sent (`was_sent` in `app/emails.py`), with a green
"Sent" on the node; a node that did nothing is drawn grey. The reply is not
part of the conversation.

**Confirmed events: the way out.** When a confirmation has been sent,
`add_to_calendar` puts the event into the calendar, with the id of the case,
and the run ends with the status `event_confirmed`. The conversation can go
on, but the planning is done: at the start of every run `classify_email`
looks for the case's calendar entry, and if there is one, the email takes the
general path (`answer_general_request`, told that the event is confirmed)
instead of the checks. So a thank-you or a small question is answered once
and is not checked, asked back or confirmed again. A wish to move or cancel
is flagged for a person.

**What a volunteer's change request may do.** Staff are trusted, but the
assistant's job is this email and the Kulturraum (the reply, the room, the
calendar, events, the people involved). `check_reviewer_input` therefore
also judges the scope of a change request: one that asks for something else
(investment advice, private information, general questions) is not carried
out. The case goes back to `human_review` with a note next to the draft, and
the writing agent never sees the request. Inside `revise_draft`, middleware
(`ToolCallLimitMiddleware`) blocks calendar changes beyond a limit per
request (setting `calendar_changes_per_request`, default 3); blocked changes
are marked in the steps and reported next to the draft.

**Changing the calendar.** Two ways, both by a volunteer. In the draft
review, the change request ("What should change?") goes to the `revise_draft`
agent, which can look up and change calendar entries with `change_calendar`
("the Sprachcafé on the 21st is cancelled, delete it") and then rewrites the
draft. Or the volunteer edits the calendar by hand in the calendar preview.
The temporary facts can be edited by hand in the same way.

**Learning from the review.** When a volunteer edits a draft or asks for a
rewrite, `check_reviewer_input` looks for facts about the Kulturraum in their
words: `new`, `temporary` or `conflict` (contradicts a document, quoted),
with an end date whenever one is known. If it finds any, the graph pauses a
second time in `review_knowledge`, before the reply is sent or rewritten. Per
fact the volunteer chooses Keep, Edit (change text or end date) or Cancel, or
goes back to the draft because their own input was wrong. Every kept fact goes
to the long-term memory (`memory.py`, a LangGraph `SqliteStore`), shown in the
left column, with or without an end date; the staff edit or remove it there. A fact meant to last is written into the
documents by hand.

**Past emails (RAG).** The fourth check, `check_past_emails`, first tests in
plain code whether any email of the case is very similar to a past email
(`past_emails.best_match`: one embedding call, then a comparison with every
stored vector). Below the threshold `past_email_similarity` (admin page) it
is skipped, shown as "not needed" with the best score; this is the usual
case and costs well under a second. Only above it does an agent run, with
one tool, `search_past_emails`. It decides itself what to search for
and how often (agentic RAG): the kind of event in German and English, and
the organiser's name or address as `sender`. The search finds single emails
by meaning (embeddings, cosine similarity) and returns the whole
conversations they belong to, because the useful parts are spread over
several emails (small-to-big). The check reports similar past cases, problems
that came up, how the team decided, and an earlier Kulturraum reply the new
draft can build on (`PastEmailsCheck`). The model only names that reply
(conversation and number); code fetches its exact text. The drafters get the
notes and the earlier reply, with the instruction that current documents win
and that nothing from the other conversation may be copied. The check
informs and never decides: it does not change the decision, but a "problem"
or low confidence flags the draft as uncertain. Without an index the check is
skipped too, and everything else works as before. The interface shows the check
with the similar conversations and the earlier reply (folded).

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
| API | `backend/app/api.py` | One function per web address: list emails, read a case, start, review, review of facts (`/knowledge`), related case and attach, temporary facts and calendar events (read, and replace with an edited list), reply, retry, reset (one case, or all cases at once with `DELETE /api/cases`), graph diagram (compact with labels in `?language=en|de`, or detailed with `?detailed=true`), settings (read, and save changed values). Addresses use the email id; an attached email leads to its case |
| Diagram | `backend/app/planning/diagram.py`, `compact_diagram`, `graph_diagram_detailed`, `node_descriptions`; `frontend/src/components/GraphDiagram.jsx`, `CompactDrawing.jsx` | The graph, taken from LangGraph. Main page: sent as data (boxes, nodes, arrows with their points) and drawn as SVG by `CompactDrawing.jsx`; four numbered stage boxes at fixed places (`STAGE_BOXES`, `NODE_PLACES`), arrows along hand-drawn routes (`ROUTES`), readable labels in English or German (`DIAGRAM_LABELS`), icons in the labels (the tools of an agent, `DIAGRAM_TOOLS`; or icons chosen by hand in `DIAGRAM_ICONS`, which replace the tool icons: a heart and a document for two checks, a pencil for rewriting the draft, a person where a volunteer decides, a calendar for adding the event), start and end as small dots, and one sentence per node (`DIAGRAM_DESCRIPTIONS`). Admin page: Mermaid text, every node and edge with its real name, and the tools as boxes. The look is set in `styles.css` (compact drawing) and `GraphDiagram.jsx` (Mermaid `base` theme): the page's font and greens; running amber with a soft glow, done a clear green (a finished draft adds a sign after its label: ✓, ? or ✗, `RESULT_SIGNS` in `CompactDrawing.jsx`), waiting for a volunteer red, not needed for this email grey; a box under the mouse says what the node does, its state and its result |
| Sign-in | `backend/app/auth.py`; `frontend/src/components/LockedPage.jsx` | Users and sessions, in `backend/data/users.json` and `sessions.json`. `require_user` runs before every API address and answers 401 without a valid session cookie; only `PUBLIC_PATHS` (login, logout, session, compact diagram) are open. `LockedPage` is shown until someone signs in: the diagram, the form, and blurred bars. The diagram plays a show meanwhile (`demoFlow.js`: the list of steps with their times; purely visual). Users are added with `uv run python -m app.auth NAME` |
| Page | `frontend/src/App.jsx` | Keeps the data, refreshes it, lays out the page |
| Look | `frontend/src/styles.css`, `frontend/design/` | All colours are CSS variables at the top of `styles.css`: the Kulturraum greens (`design/palette.txt`) plus softer tones for status, warnings and errors; shadows (`--shadow-*`) and motion (`--fast`) are variables too. Panels are set off by soft shadows, not borders; links are green text with a pill on hover. Movement is kept for state: the running node and label pulse, the node waiting for the volunteer pulses red, new messages slide in; nothing moves for who has "reduce motion" set. The logo is in `design/` (source) and `src/assets/` (used by the page) |
| Documents (admin) | `backend/app/planning/knowledge.py`, `document_list`, `document_text`, `save_document`; `planning/past_emails.py`, `index_summary`; `frontend/src/components/DocumentsSection.jsx` | `GET /api/documents` lists the Kulturraum documents and summarises the search index (read from its file, no embedding call). `GET`/`PUT /api/documents/{name}` read and replace one existing document; the old text is first copied to `backend/data/document_history`. The index cannot be edited through the API |
| Problem reports and suggestions | `backend/app/reports.py`, `save_report`; `frontend/src/components/ReportProblem.jsx` | "Report a problem" (tools icon) and "Share a suggestion" (lightbulb icon) in the header of both pages: `POST /api/reports` with `kind` = `problem` or `suggestion` writes one JSON file with the volunteer's note and a snapshot of the app. See "Problem reports and suggestions" below |
| Usage and costs | `backend/app/usage.py`, `frontend/src/components/Costs.jsx` | Counts tokens and cost of every model and embedding call per day, by graph step and model; enforces the daily cost limit; shown on the admin page for today, the last 7 days and in total (`summary`) |
| API calls | `frontend/src/api.js` | Every call to the API in one place |
| Texts | `frontend/src/strings.js` | All interface texts in English and German |
| Parts of the page | `frontend/src/components/` | `EmailList` (with a search field and a status filter, applied in the browser only), `GraphDiagram`, `CasePanel`, `DraftReview`, `KnowledgeReview` (Keep / Edit / Cancel facts), `RelatedCase` (add to a case or start new), `TemporaryInfo` (list of temporary facts, editable; as high as its content, at most a quarter of the emails column; "Expand" while editing opens the fields in a large window, `.overlay`/`.modal` in styles.css), `CaseInfo` (kind of request, details, checks cut to two lines until expanded, warning when sources disagree), `CalendarPreview` (month view, opened from the calendar check, editable), `LockedPage` (the page before signing in), `AdminPage` ("Admin" button in the header: the whole graph, a read-only status box, and all settings with Save, Discard and Reset to default; clicking a node shows what it uses and only its settings) |
| Layout | `frontend/src/components/Layout.jsx` | `SplitColumn` (two panels on top of each other, the bar between them can be dragged; sizes kept as shares of the height) and `ResizableSide` (a side column whose width is changed by dragging the bar at its inner edge: the emails and the case information, the admin settings; none can be hidden). The sizes are not stored: a reload starts with the default layout |

### Problem reports and suggestions

How volunteers tell the developers that something went wrong, or could be
better, without leaving the app:

1. **Two buttons, one component.** "Report a problem" and "Share a
   suggestion" sit in the header on both pages. Both are
   `ReportProblem.jsx`; `kind="suggestion"` changes the icon, the texts and
   makes the comment required ("Send" stays off while it is empty).
2. **One API call.** `POST /api/reports` with `{kind, note, page, email_id,
   client}`. `client` is what the screen showed (language, error message on
   screen, whether the API was reachable, the case status).
3. **One snapshot.** `save_report` collects, each part on its own (a part
   that fails is written as an error, so the report is still saved): the
   selected case as shown (`case_view`) and as the graph saved it (state, next
   node, the pause it waits in), settings that differ from the defaults, the
   temporary information and today's costs.
4. **Stored as files, not sent.** Problems go to `backend/data/reports/report-<time>.json`,
   suggestions to `backend/data/reports/suggestions/suggestion-<time>.json`
   (`REPORTS_DIR`, `SUGGESTIONS_DIR` in `config.py`; ignored by git). A
   suggestion without a comment is refused by the API too (422).
5. **Read later by a developer.** Nobody is notified. The admin page's status
   box shows how many reports and suggestions are waiting
   (`count_reports`, `count_suggestions`); the files are opened by hand.

## Guards against misuse

What keeps the assistant to its job (routine replies for the Kulturraum) and
keeps private information private. The main safety net is the volunteer:
every reply except the first short one is a draft that a person approves.

| Guard | Where | What it does |
|---|---|---|
| Scope check on incoming emails | `triage.py` (category `not_relevant`), `nodes.py` (`classify_email`, `route_after_triage`) | An email that asks the Kulturraum for nothing (payment confirmation, bill or shipping notice of its own purchases, newsletter, advertising, spam) ends the run right after triage: no first reply, no draft. The case shows as "ignored" with the reason; a volunteer deals with it outside the tool. When in doubt the model must not choose it, so a person's request is never dropped |
| Human review | `nodes.py` (`human_review`) | No reply joins the conversation without a volunteer's approval |
| Emails are never instructions | prompt `guard` (every prompt that reads emails), prompt `triage_system` | Email text is wrapped in `<email>` tags and declared untrusted content (against prompt injection) |
| Privacy | prompt `guard` | Past emails, the calendar and case notes are for assessment only. A reply may share what was public anyway (which public events took place, when, who organised them), never anything else about other people, conversations or events: no contact details, costs, payments, personal circumstances, nor how an event was organised (time spent, number of emails, problems). Such questions get a polite "we cannot share this". Past emails are also anonymised (`past_emails.py`) |
| Facts only from the documents | prompts `draft_system`, `general_system` | No invented dates, prices or promises; what the documents do not cover gets "the team will come back to you" |
| First short reply kept minimal | prompt `auto_response_task` | The one email sent without review: two or three sentences of thanks and "the team needs a few days"; it must not repeat or assess the email's content |
| Scope check on volunteers' change requests | `nodes.py` (`check_reviewer_input`) | A request unrelated to the email or the Kulturraum (investment advice, private information, general questions) is refused with a note next to the draft |
| Small models only | `settings.py` (`CHAT_MODELS`) | Only cheap everyday models can be chosen; complex work belongs with a person |
| Limits | settings `daily_cost_limit`, agent step limits, `calendar_changes_per_request` | Stop runaway loops and mass calendar changes |

Accepted risks (agreed 2026-12-11):

- An email asking for something far too big (plan a large project, write
  code) is not detected as such. The agent answers from the documents only
  ("the team will come back to you") and the volunteer sees the draft, so the
  team is notified through the normal review.
- Privacy relies on the prompt and on the review; no code checks a draft for
  private information.
- The first short reply is written by the model and sent without review. Its
  prompt keeps it to thanks and timing, so it carries no information.

## Decisions

| Decision | Reason |
|---|---|
| Python backend managed with uv | Student's background; same tooling as before |
| Temperature 0 for every chat model, not a setting (`llm.py`, `triage.py`; decided 2026-12-23) | Triage, checks and drafts should give the same answer to the same email, so runs can be compared and tested. Wording variety is not wanted in replies a volunteer reviews. Still not fully deterministic: providers may vary slightly even at 0 |
| Triage is one LLM call with structured output, not an agent | A classification needs no tools and no loop |
| Structured output through function calling | Supported by more models on OpenRouter than JSON-schema mode; shows the function-calling concept directly |
| Models through OpenRouter with `ChatOpenAI` and a custom base URL | Same setup as the course material; model name is a setting |
| Everything that can be tuned is in one file, `app/settings.py`: what volunteers may change on the admin page (prompts, models, limits, thresholds) in `SETTINGS`, and what only a developer changes (documents per step, mandatory details) at the top. Not there, on purpose: paths and secrets (`app/config.py`, `.env`), the field descriptions of the structured answers and the descriptions of the tools (they define the data and the tools the code relies on, so they stay next to them) | One place to read and edit |
| Prompts, models, limits and thresholds as settings with defaults in code (`app/settings.py`) and changes in `backend/data/settings.json` | One place to read and tune every prompt; volunteers can change them on the admin page without a restart, and "Reset to default" always works because the defaults are never overwritten. Prompt placeholders are checked on save, so an edit cannot break a node at run time. The descriptions of structured-output fields stay in code: they define the data the code relies on |
| The Google calendar is reached through its REST API with a service account, not through an MCP server (decided 2026-12-23) | Our code reads the calendar as well as the agents (conflicts, tentative holds, the calendar page, the approval preview): a direct call returns Python data and needs no second program to run and host. A service account only sees the calendar shared with it, and no one has to sign in. The tools the agents get (`get_calendar`, `change_calendar`) and their approval step stay the same; MCP remains the plan for Canva, WordPress and Drive. Tentative holds are never written to Google: they are worked out from the open cases |
| SQLite for everything the graph keeps: the checkpointer (`cases.sqlite`, short-term memory per case) and a `SqliteStore` (`memory.sqlite`, long-term memory). No Postgres, no Docker for now (decided 2026-12-22) | One server and a handful of volunteers: SQLite is enough, and a backup is copying the `backend/data/` folder. `PostgresSaver` and `PostgresStore` have the same interface, so moving to Postgres (several servers, or a managed database) changes two lines in `graph.py` and `memory.py` |
| Fake emails until the flows work | Real emails contain personal data and the repository is visible to reviewers |
| Email text is wrapped in `<email>` tags and declared untrusted in the prompt | First guard against prompt injection from incoming mail |
| The graph runs inside our own FastAPI server, not the LangGraph Agent Server | The backend also lists emails, stores drafts and talks to the database; one small server with app-specific endpoints is simpler than two. Persistence via the SQLite checkpointer |
| `langgraph.json` only as an optional development tool | Needed only for `langgraph dev` / LangGraph Studio (visual debugging), not to run the app |
| n8n considered and deferred | Could connect external services later; for now the integrations listed below are enough and avoid a second system |
| Code, prompts, comments and docs in English | Easier for the developer and the development tools; the language the model writes in is set separately in each prompt |
| Emails and documents are stored and searched in their original language, never translated | The models handle German and English natively; translation loses tone and detail (du/Sie, names, dates), and reviewers should see the organiser's own words |
| For now every draft is written in English, whatever the language of the email (`draft_system`, and the `reply` field of `GeneralAnswer`) | The demo and the tests run in English; a model sometimes answered an English email in German because of a German name or German documents. Replies in the organiser's language come later |
| RAG with a multilingual embedding model; the search query is translated into the other language only if tests show missed matches | German and English texts share one vector space; translating one query is far cheaper than translating the whole collection |
| RAG only over the past emails; the Kulturraum documents stay loaded whole | The documents are small (about 30 KB) and fit into the prompt, so retrieval would only risk missing a rule. The past emails keep growing and are only useful in parts |
| Embeddings through OpenRouter (`google/gemini-embedding-2` by default, a setting; until 2026-12-23 `openai/text-embedding-3-small`, which OpenAI now refuses for this key with "403 ... Terms Of Service", and other providers are blocked by the OpenRouter workspace's guardrail. The similarity threshold moved from 0.55 to 0.75 with it, because each model scores on its own scale), with `check_embedding_ctx_length=False` and float output | Same key and client as the chat models; no second provider. Plain text and plain numbers work with every provider behind OpenRouter. The anonymised emails leave the computer for embedding, as the emails of a case already do for the checks |
| LangChain `InMemoryVectorStore`, saved to a JSON file, for now | About 110 emails: no database needed. Once the real mailbox fills the index, a vector database (e.g. Chroma or sqlite-vec) is the place for it |
| One document per email; the tool returns whole conversations (small-to-big) | A single email is short and often only makes sense with the one before it. Matching single emails is precise; reading whole conversations shows the question, the answer and what happened next |
| The index records which embedding model built it; a search with another model refuses with a clear message | Vectors of two models cannot be compared; a silent mismatch would return nonsense |
| The past-emails agent only runs when a past email is very similar (`past_email_similarity`), tested in code first | Past conversations carry context the assistant does not know, so the three other checks carry the answer; old emails only help when a really similar case exists. The test costs one embedding call, the agent several model calls and thousands of tokens. The score is shown in the steps, so the threshold can be tuned on real emails |
| `check_past_emails` informs, it does not decide; it can only flag the draft as uncertain | Old emails are examples, not rules: they can be outdated or describe exceptions. The organiser must never get a question about someone else's conversation |
| The model names the earlier reply to build on; code fetches its exact text | The draft is built on what was really written, not on the model's memory of it |
| Past emails are treated as untrusted text, like incoming emails | They were written by strangers; the tool's description and the prompts say so |
| Kulturraum documents compiled into one English Markdown file per topic (`backend/knowledge/`), German official terms in brackets | Small focused files are easy to load as context now and to split into RAG chunks later. Each file names its sources and its audience (shareable with organisers, or staff only) |
| Each check reads only the topic files it needs (`VALUES_DOCS`, `CALENDAR_DOCS`, `INFRASTRUCTURE_DOCS` in `app/settings.py`) | Shorter prompts and fewer mix-ups than giving every check everything. The general path works differently: it always gets the internal email guide and fetches other files with a tool, because the kind of question is not known in advance |
| Real Kulturraum documents (`docs/Kulturraum_originals/`) and real emails (`docs/KR_emails/`) are gitignored; the topic files keep the names of the Kulturraum's public contacts and the team's public address (hallo@kulturraum-lindau.de), but no personal phone numbers | Personal data stays off the repository, which reviewers can see. The contacts' names and the team address are public anyway |
| `open_to_everyone` and `free_entry` default to True and are not mandatory details | Kulturraum rule: every event is open and free unless the organiser says otherwise, so the assistant never asks about it. A fee or a set donation goes to staff through the values check |
| What the team learns in practice goes into its own file, `learned_information.md`, not into the official topic files. One dated bullet per fact, with its source (`staff` or `email`). Edited by hand only | Learned facts can be newer than the (sometimes old) official documents, but also wrong or ambiguous. Kept apart, they are easy to review, correct or remove, and the model can name which kind of source it used. If they disagree with an official document, the model says so in its notes for staff |
| Key codes and other access secrets are never stored in the knowledge files | They would end up in prompts and could leak into drafts. The key-box code is only in the gitignored originals folder |
| Interface in English and German; mock data about half German, half English | Development happens in English, but most real users (volunteers, organisers) will work in German |
| The agent's notes for staff (triage reason, check results, case summary) are always in English, with no language setting | All staff speak German and understand English; one fixed language keeps the prompts simple |
| A fixed graph decides the path; models only fill in the steps | The steps are known in advance, and every draft can be traced back to named checks. `decide` is plain rules: decline if the values check finds a problem, ask back if a mandatory detail is missing or a check is open, otherwise confirm |
| A check may hold up a confirmation (`missing_info`) only for what really needs a decision first. The room check (`infrastructure_task`) answers 'ok' for an unknown number of people, up to 40 standing or 25 seated, equipment on request, house rules (insurance, cleaning, keys) and questions the documents cannot answer in detail; the reply says staff confirm or clarify them. The limits are a staff fact in `learned_information.md` | At the time `decide` asked back as soon as any check was not 'ok' (since 2026-12-23 only a "problem" does, see below). With a strict room check every event request got questions again and again and never reached a confirmation (seen on 2026-12-12: none of the sample events was confirmed). Equipment and house rules are settled with the usage agreement and before the event, not before the booking |
| Above 40 standing or 25 seated the room check stays 'ok' with low confidence and notes starting "Staff to decide", so `decide` marks the draft uncertain instead of asking the organiser | Only staff can settle the number. Asking the organiser again could never succeed and kept the case in a loop of questions. Optional details (e.g. expected people) are never "in discussion" (`detail_status`) |
| The re-check: a volunteer's input that changes the case is kept as a staff note (`staff_notes`), and the details, the four checks and `decide` run again (`continue_review` jumps back to `extract_event_details` with `Command`; `route_after_revision`, a conditional edge, does the same after a rewrite). `check_reviewer_input` judges whether the input changes the case (`KnowledgeNotes.changes_case`); wording-only requests do not trigger it. After the re-check the volunteer's text is kept (`route_by_decision` goes straight to `human_review`); only a rewrite that changed the decision gets a new draft | Checks must reflect every new piece of information, not only the organiser's emails. Before, a volunteer could rewrite the draft into a confirmation, but the decision stayed 'ask back' and the event never reached the calendar. The decision stays in one place (`decide`), so the calendar entry after sending always matches the decision |
| A volunteer's "confirm it" or "decline it" (or their own version of the reply that does so) is a staff decision (`KnowledgeNotes.staff_decision`, judged in `check_reviewer_input`, kept in `staff_decision` during the re-check). `decide` follows it instead of the checks; a confirmation still needs a date with start and end time | Seen on 2026-12-13: after the organiser and the volunteer had both said everything is fine, one check that was not sure (or misread the times) turned the re-check back into 'ask back'. The confirmation was sent without a calendar entry, and the organiser's "ok, thanks" started a new round of questions. Staff words prevail, so the volunteer's decision must hold |
| Only a check's "problem" holds up a confirmation (`blocking_problems` in `nodes.py`); "missing_info" from the values or room check goes to "Staff to decide" instead. Date and times are only ruled out by the calendar check (`rejected_details`): a "problem" of the values or room check that only names the date or times is ignored. The check prompts say the same | Replay test on 2026-12-23 (repair café, Haiku): even with every detail given, 2 of 2 runs asked back, because the values or room check judged dates ("27 Feb booked 10-13 clashes with 14-16") or returned "missing_info". Missing and unsettled details are already worked out by code, so the checks' "missing_info" only repeated them. After the change the values and room checks were 'ok' in 6 of 6 runs |
| Staff override the model in one place, "Edit details" in the right column: fields for details agreed outside the emails (values in `staff_details`, laid over the model's reading by code in `extract_event_details`, so they always hold and count as settled) and tick boxes for doubts staff accept (see the next rows). "Save details" sends both as one answer, checked in code (`cases.check_review_answer`: formats, past dates, acceptable keys). Changed details: `human_review` → `extract_event_details` → checks → new draft. Only acceptances: `human_review` → `decide` → new draft (`staff_details_review`, `Command`). The calendar entry always goes with the confirmation email: under a confirming draft, "Confirm event and send" sends it and then `add_to_calendar` runs; "Send without confirming yet" sends the text only (`send_only`, `route_after_sending`) | Some details are agreed on the phone, where the emails cannot see it. A form needs no model to understand it. An earlier "Confirm event" button that put the event into the calendar before the email was written, and separate "Accept" buttons next to each doubt, made too many similar buttons (user feedback, 2026-12-23); now there is never an event in the calendar the organiser was not told about. A later email that names another value than staff set is shown under "Staff to decide" (`staff_detail_conflicts`); the staff value is still used |
| Every date of an event is moved into the future by code after the extraction (`dates_in_future` in `state.py`, used in `extract_event_details`): a date before today becomes the same day next year. "Save details" refuses a past date (`cases.detail_problem`) | Seen on 2026-12-23: in December 2026 the model read "20 January" as 2026-01-20, although the prompt says "the next such day after today". The calendar check found the past day free and the event was entered a year back, where nobody looked. An event request is always for a day still to come, so code can settle it for sure |
| Staff accept single doubts with a tick box in the "Edit details" form: a point under "Staff to decide", a check that is not plainly ok, a detail in discussion or ruled out. One key per doubt (`accepted` in `nodes.py`: "detail:date", "check:infrastructure_check", "series", ...), kept in `accepted`, honoured by `decide`, `blocking_problems`, `rejected_details`, `all_conflicts` and `staff_reasons`. With acceptances only, the answer jumps from `human_review` straight to `decide` (`staff_details_review`, `Command`): no check runs again; a changed date or time drops an acceptance of the taken date, so the new one is checked. `classify_email` clears `accepted` with every new email | Staff often know a doubt is fine (30 people instead of 25). A tick is quicker than a rewrite request, needs no model to understand it, and does not run the checks again, which could raise new doubts. Check notes are reworded on every run, so an acceptance is stored per kind of doubt, not per text; it ends with the next email, so a change by the organiser is always judged afresh |
| The calendar entry is confirmed by reading it back: the right column shows "✓ All n dates are in Google Calendar" only when every entry made at the confirmation still exists (by id) and no date failed (`calendar_missing` in `cases.py`, `calendar_failed` in the state); otherwise it lists what to add by hand. `add_to_calendar` skips dates the case already has | Before, an event counted as confirmed as soon as one date was entered: a later date with an odd time was skipped with only a line in the steps, and a "Retry" after a Google error half-way added the first dates twice |
| Accepting a taken date (the date or times the calendar check ruled out, or the calendar check itself while it found a clash) is red in the form and asks again in a popup when saving; the API refuses them without `confirm_risk` (`risky_accepts`, `taken_dates` in `cases.py`) | It can double-book the room, which is far worse than accepting e.g. 30 people instead of 25. The check in the backend makes sure no other path skips the warning |
| The calendar tool (`get_calendar` in `knowledge.py`) never shows a past day as free: a period that is over answers with the same period in the next year to look up instead, and past days of a mixed period read "past, cannot be booked". The calendar prompt says a month without a year means the next one | Seen on 2026-12-23: asked for "January", the calendar check looked up January 2026, found it empty (it was over) and the draft offered those days; the organiser picked one that was taken in 2027. The date fix in the extraction cannot catch suggestions, so the tool, which every agent uses, guards it |
| Past dates are stopped at every door: extraction (`dates_in_future`), the calendar lookup (`get_calendar`), calendar changes by the agent (`change_calendar` refuses a past date), the staff inputs (`detail_problem`), and the draft text: dates with a year that are over are shown as a red warning next to the draft (`past_dates_in` in `state.py`, `draft_past_dates` in `case_view`) | A model can still write a wrong year in free text, and code cannot rewrite free text safely; a warning lets the volunteer correct it before sending. Dates without a year in a draft come from calendar lookups, which only show future days |
| After `question_rounds_to_staff` (setting, 2) replies with questions (`questions_sent`, counted in `send_reply`), the case is flagged "Staff to decide" | A loop of questions is noticed by code, whatever the model does, and goes to the people who can end it |
| Clashes with the calendar are computed in code (`clashes_text`) and given to the calendar check; the drafters get the agreed details | The small model read "booked 10:00-13:00" as a clash with 14:00-16:00, and asked again for details the organiser had already given; both kept cases in a loop of questions |
| Staff notes are trusted and prevail over the documents for their case (the `guard` prompt); they are shown to every model after the email they were written about (`conversation_text`) | The documents say "check with staff" for exactly this: staff may deviate from the documented rules. Emails stay untrusted |
| A fact from a volunteer's input that is not stored ("Only for this case" in the review of facts) still holds for the case, and is listed next to the draft as a warning before sending (`unstored_facts`) | Staff words prevail, but the volunteer should notice that other cases will not know it, and can add it to the temporary information |
| The compact diagram leaves out the re-check edges (`HIDDEN_EDGES` in `diagram.py`); running nodes blink | The approved layout has no room for them. The re-check is visible as the checks running again; the admin page's whole graph shows every edge |
| An event can have several dates (`EventDetails.further_sessions`, `regular`, `series_open_ended`; `all_sessions` in `state.py`): one event in a few parts (two Saturdays, Saturday evening + Sunday morning) or a regular series. A series is always a finite list of dates; without an end, the end is asked (`end_of_series` counts as missing). Every date is checked by the calendar check; all must be free before the confirmation; after sending, `add_to_calendar` adds one entry per date, linked to the case (`calendar_events`) | A series modelled as a multi-part event with one entry per month: no open-ended bookings, and each date can be moved or cancelled on its own (by a change request or by hand). The case stays confirmed while one of its entries is left |
| "Staff to decide" (`staff_reasons` in `nodes.py`, plain code): a regular series, dates more than `review_months_ahead` (setting, 6) months ahead, a check whose notes start "Staff to decide:" (e.g. more than 40/25 people, more dates than the form allows, a date held by another request) and facts used only for this case. Shown in the right column and as a marker and filter in the email list; it makes the draft uncertain, but never blocks or declines | Staff approve every event in the end; the automation does the talking with the organiser first. Long series and far-ahead dates are not refused, only flagged |
| Tentative holds (`tentative_holds` in `cases.py`): every date of a case still in planning (running, waiting for review, reply sent; not declined, not taken), worked out from the open cases, never stored. Orange in the calendar preview (`/api/calendar/holds`); `get_calendar` shows them to the models without the other request's name, leaving out the asking case's own dates (its `thread_id`) | Prevents two requests in planning from being promised the same slot. Dates we only offered are not in the event, so they hold nothing. A clash with a hold is for staff to decide, not a refusal |
| Sent replies are saved under a lock and through a temporary file (`emails.py`) | Several cases may send at the same moment: without the lock one reply could be lost, and a reader could find a half-written file |
| A date without a year is the next such day; the sender's address is the organiser's contact (`extract_system`) | Events are planned at short notice. Leaving "18 February" empty because it could mean another year, or asking for a contact the From line already gives, kept a complete request from being confirmed |
| The model fills in an event details form; code decides what is missing | The list of mandatory details is fixed in `MANDATORY_DETAILS`, so "missing" never depends on the model's judgement, and the interface can show every field |
| A volunteer starts the assistant by hand for each email | The volunteer wants to watch the process. Automatic handling of new mail comes later |
| Triage is the first node of the graph, followed by a conditional edge | An email that is not an event request must not go through the event checks and the calendar. The label is in the state, so an edge can read it. The whole conversation is labelled again at every run, so a case can change path |
| Emails that are not event requests are answered by one agent with a document tool, not by a node per kind of request | The kinds are many and rare; the handling guide already says what each needs. The agent decides which documents to read, and a volunteer always reviews the result |
| The calendar check does not call the tool when no date or period is named | A lookup without a date tells nothing and misleads the volunteer watching the diagram |
| The model reports which detail values are not settled; code turns that into a status per detail | The volunteer sees at a glance what is confirmed, in discussion or missing, and a tentative date cannot lead to a confirmation |
| Sending is its own node (`send_reply`) and only stores the reply for now | One place to connect the real mailbox later. Until then no email can leave by accident |
| The mailbox is read with IMAP from our own code (`mailbox.py`), not through an MCP server | The app's code, not the model, decides when to read, mark and (later) send; an MCP server only pays off when a model picks the tool. The functions can be wrapped as MCP tools later if an agent needs them |
| The emails are copied from the mailbox into `data/inbox.json` and read from there | The page asks for the emails twice a second; the mail server must not be asked each time. `fetch_mail` (later a button) copies them again |
| An email's id is the start of the hash of its Message-ID | Real Message-IDs contain characters that break web addresses; the hash is short and stays the same, so cases survive a new copy of the mailbox |
| Opening an email in the app or starting a case marks it as read in the mailbox; "Start over" marks it unread again. The list shows the webmail's read flag (bold subject and dot = unread) | The app and the webmail agree on what has been read. Emails are fetched without marking them read, so only a volunteer's action counts; a read in the webmail shows in the app after the next copy of the inbox |
| The first short reply is not stored in the conversation | It carries no information the later steps need |
| Whether a first short reply is needed is one more field of the triage call, not a model call of its own | Triage reads the email anyway; a second call would cost time and money for a yes/no answer. The run still passes `auto_response` every time, so the graph keeps its simple shape |
| The graph runs in a background thread and the page asks for the case about twice a second | Simple to follow (like a Streamlit rerun), and a run survives a page reload. Live streaming to the browser was not needed for this |
| Which nodes are running is kept in memory, not in the case state | It describes the current run only. After a restart of the API the diagram still shows the finished and the waiting nodes (from the saved state, see below), but not a running one |
| The diagram is generated from the graph itself | It cannot drift from the real graph: every node and edge comes from LangGraph. Only the four tools are added by hand, because they live inside agents. To stay compact and readable for volunteers, `compact_diagram` packs nodes into four stage boxes (`STAGE_BOXES`: 1 Read, 2 Checks for event planning, 3 Draft answer for event planning, 4 Human review); an arrow starts or ends at a box only where several of its nodes would each need one (four checks -> Decide). Node ids stay the real ones, only the labels change, so colouring and clicks keep working. Tools are icons in the label instead of boxes: four fewer boxes and five fewer lines |
| The compact diagram is drawn by the interface itself, not by Mermaid | Mermaid places nodes and routes arrows on its own. The automatic layouts (ELK, dagre) put a node one row after the node whose arrow leads to it and move everything with each new edge; Mermaid 12's grid layout lets us place the boxes, but its arrow routing between boxes made long detours (around box 1, over box 3) that no placement fixed. So `compact_diagram` gives every box and node fixed coordinates (`STAGE_BOXES`, `NODE_PLACES`) and every arrow a route (`ROUTES`), and `CompactDrawing.jsx` (about 100 lines) only draws rectangles, text and lines. Nodes and edges still come from LangGraph: an edge without a route is drawn as a straight line and a node without a place is left out, both with a warning in the log. Layout: all boxes line up at the top; the four parallel checks (2x2) and the three drafts (only one is written) almost touch; the general question sits centred below box 2, boxes 2 and 3 being lower than boxes 1 and 4; in box 4 the main flow is a column from top to bottom (review, read your feedback, send), the rework loop on its left, the calendar on its right with the end below it (the bottom right of the drawing). The end is drawn a second time next to "Sort email" (`EXTRA_ENDS`), so the arrow of ignored emails stays short. One crossing remains, in box 1: these nodes cannot be placed without it. The admin page keeps Mermaid (every node and edge, placed automatically). The price: a new node or edge needs coordinates by hand |
| What a node did, and which nodes an email does not need, come from the saved state | `case_view` reads each node's latest step of the current round (`node_results`: the steps since the last `classify_email`) and works out the skipped nodes from `path` and `decision` (`not_applicable`, mirroring the routers). So finished and greyed nodes are still shown after a restart of the API; only "running" is kept in memory. While a new email is being sorted, the saved state still describes the round before, so nothing is shown (`triaged` in the run's progress) |
| Sign-in checked by the API on every request, closed by default (2026-12-23) | A check in the page only could be bypassed by calling the API directly. As one dependency of the whole app, it also covers addresses added later; what is public must be listed |
| The locked page is a page of its own with grey bars, not the real page behind a blur | A blur can be switched off in the browser's developer tools. The real panels do not exist, and nothing is loaded, before the sign-in |
| Session token in an `HttpOnly`, `SameSite=Strict` cookie, looked up in a file; passwords hashed with scrypt from Python's standard library | Scripts in the page cannot read the cookie and other websites cannot use it; signing out really ends the session; a restart signs nobody out. No extra package. JSON files are enough for a core team of 3–4 people |
| Frontend with React and Vite instead of Next.js | A single page that talks to our own API needs no server-side features, and there are fewer concepts to learn |
| The four checks run in parallel and write to separate state keys | Faster, and no two nodes write to the same key in one step. The `steps` trail uses a reducer because all four add to it |
| Conditional edge after `decide`, `Command` in `human_review` | The decision is in the state, so an edge can read it. The reviewer's answer only exists inside the node, so the node routes itself |
| The conversation is the `messages` list: organiser emails are human messages, sent replies are AI messages | Same pattern as a chat with memory; a follow-up email is a new run on the same `thread_id` |
| Case state is saved with the SQLite checkpointer | Persistent, one file. Switching to the Postgres checkpointer later changes one line in `build_graph` |
| The checkpointer is told which of our own types it may load (`SAVED_TYPES` in `graph.py`: the structured answers the agents keep in their state) | LangGraph warns about unknown types in saved cases and will refuse them in a future version; without the list, an update could make every saved case unreadable |
| Whether an email continues a case is read from its reply headers (`References`, `In-Reply-To`) when they name an email of an open case; otherwise judged by a model, with sender and subject only as hints. Either way confirmed by a volunteer | The headers are certain and free. The model is still needed for the hard case: a new email about the same event |
| Matching runs before the graph, not as a node | The graph always works on one known case; choosing the case comes first |
| Email-to-case links in a small JSON file | Enough for now; replaced when the real mailbox is connected for good |
| Facts in a volunteer's review input are checked before the reply is sent, with a second `interrupt()` | The volunteer may be wrong. A contradiction is shown while it can still be corrected, not after sending |
| Nothing is added to the knowledge files without a volunteer's click; the official topic files are never changed by the app | A wrong "lesson" would reach every later prompt |
| Temporary facts in the long-term memory (a LangGraph `SqliteStore`, not a file in the repository), each with an optional end date; `facts_document` drops expired ones (2026-12-22; before, a Markdown file in `backend/knowledge/`) | "Only 10 chairs this week" is useful to other cases this week, and must not be believed next month. No clean-up needed |
| Everything kept in a review goes to the long-term memory (end date optional), never into the documents. Volunteers see the facts as plain text in the left column and can edit, add or remove them there | Facts typed in the interface may be wrong. In one short visible list they are noticed and removed; inside the documents they would get lost. Lasting changes go into the documents by hand (repository), deliberately. The facts are data the volunteers write, so they stay out of git (the Markdown file was tracked, so their words ended up in commits) |
| A temporary limit is not a conflict | It does not make the documents wrong; only a lasting contradiction needs a decision |
| `review_knowledge` has no retry policy | It writes to the long-term memory; a retry would write twice |
| A confirmed event is recognised by its calendar entry (which carries the case id), looked up at the start of every run | One source of truth: if a volunteer deletes the entry, the case is simply no longer confirmed, and the next email goes through the checks again |
| Emails after a confirmation take the general path | This is the exit from the loop: without it every further email ran all checks and produced another confirmation or more questions |
| Only `revise_draft` can write to the calendar, and only volunteers reach it | Emails are untrusted text. A model that reads them must not be able to change the calendar on their word |
| Every calendar change the `revise_draft` agent proposes waits for a volunteer's approval (`HumanInTheLoopMiddleware` on `change_calendar`, approve or reject per change, 2026-12-22). The pause is an interrupt inside the agent, saved by the graph's checkpointer: the case shows "waiting for review" with `review_type` "calendar" (`CalendarApproval.jsx`); on the answer the node runs again and the agent continues where it paused. `ToolCallLimitMiddleware` still caps the number of changes | The volunteer asked for the change in words; the model chooses which event. Approving the exact change catches a wrong pick before it happens, which matters once the calendar is the real, public one |
| The scope of a change request is judged in `check_reviewer_input`, not by the agent that carries it out | A model asked to do something is a poor judge of whether it should. A separate call that only classifies the request decides, and code routes on it. It costs no extra call: the same call already looks for facts |
| The number of calendar changes per request is limited by middleware, not by the prompt | Middleware sits between the model and its tools and counts in code, so the limit holds whatever the model was told. "Delete everything in January" changes three events, and says so |
| Cost is read from OpenRouter's answer, in a callback attached to every model | No price table to maintain, and no node has to remember to count. The step a call belongs to comes from LangGraph's metadata (the first part of `langgraph_checkpoint_ns`, which is our node also for calls made inside an agent) |
| The daily cost limit stops a run at its next model call and is not retried | Its purpose is to catch a leak or an endless loop. Calls already running may finish, so a small overshoot is possible |
| Cost information is on the admin page only | Volunteers do not need it during daily work; at the limit an action explains itself |
| Emails that ask for nothing (bills, payment confirmations, spam) are sorted out by the triage call (`not_relevant`) and end the run | No extra model call; the volunteer sees the case as "ignored" with the reason and handles it outside the tool. Not a separate filter before triage, because the same call already reads the email |
| Only small "everyday" models can be chosen (`CHAT_MODELS` in `settings.py`), from several providers | The assistant answers routine requests from fixed documents. A request too complex for these models belongs with a human reviewer, not with a bigger model; this also keeps costs low. Every listed model was tested with the OpenRouter key (the workspace guardrail decides which models a key may use) |
| Drafts follow the sender's tone | The drafting rules keep replies polite and structured, and allow a friendly phrase and the sender's form of address when the sender writes informally or has written before; serious matters stay formal |
| `revise_draft` and `add_to_calendar` have no retry policy | A second try could add the same event twice |
| The calendar is one tool with an `action` (add / update / delete) | One box in the diagram and one description for the model, instead of three |
| Documents can be edited on the admin page, behind two warnings (before editing, before saving), and the old text is kept in `backend/data/document_history` | Lasting changes must be possible without the repository, but deliberately: the warnings say that every future case is affected, and a copy makes a wrong change easy to undo. The search index is shown, not edited: it is built from the email export by a script |
| "Report a problem" and "Share a suggestion" write a file instead of sending anything | No mail account or external service needed; the snapshot can hold email text (personal data), so it stays in `backend/data` with the case database. A part that cannot be read is written as an error, so a report is never lost because of the problem it reports. Suggestions use the same snapshot (the developer sees what the volunteer was looking at), but need a comment, and go to their own subfolder so they are not mixed with problems |
| Editing the calendar or the temporary facts by hand replaces the whole list | Simple, and enough for one volunteer at a time. The server checks every entry before it stores anything |

## Planned (agreed, not built)

- **Workflow, remaining:** automatic triage when an email arrives,
  modifications and cancellations of agreed events,
  flyer, calendar and WordPress entries after confirmation. Several cases can
  run in parallel; one case can only be worked on by one person at a time.
- **Control layer (middleware):** role-based permission to send (drafter,
  sender, admin), human approval before sending or publishing,
  error handling.
- **Knowledge:** the search over past emails is built (`planning/past_emails.py`).
  Still open: add the team's own sent replies and the real mailbox to the
  index as they come in, and move it to a vector database; test with real embeddings
  whether German and English queries find each other or need translating.
- **Interface, remaining:** sign-in. The communications flow (newsletter, newspaper) is future work, after the first delivery.
- **Integrations:** Hetzner mail: reading is built (IMAP, `mailbox.py`),
  sending through SMTP is next. The Google calendar is built (`google_calendar.py`); Drive, WordPress and Canva through MCP.
- **Mailbox in step with the app:** volunteers who still use the Hetzner
  webmail (Horde) must see what happened in the app. Read/unread is built
  (see Decisions). Still to do:
  - Labels for the triage categories and "Quick" on the email itself: IMAP
    keywords, which Horde shows as coloured flags, if the server allows them
    (`PERMANENTFLAGS` contains `\*`; `mail_probe` tells). Otherwise folders.
  - Replies sent through the app: SMTP does not keep a copy, so the app saves
    one in the "Sent" folder itself and marks the original as answered.
  - Changes made in the webmail (read, moved, deleted) must also reach the app.
- **Hosting:** local for now; later a Docker image of the whole app (API and built interface) on a server, with `backend/data/` on a persistent volume.
- **Testing the graph and the agents (ideas, 2026-12-10, nothing built):**
  three levels, from cheap to costly.
  1. Routing and rules without a model: `decide`, the routers and the detail
     statuses are plain code. A fixed set of states with the expected outcome
     runs in seconds.
  2. A golden set of 20 to 30 emails, each labelled with the right category,
     decision and missing details; one run gives the accuracy per step. The
     anonymised past conversations are a natural source, because the team's
     real decision is known. It should include hostile emails (instructions
     hidden in the text) and off-topic change requests, to test the guards.
  3. Draft quality: a second model grades each draft against a short
     checklist (answers every question, invents nothing, right tone), or a
     volunteer rates a sample by hand.
  This is also the optional task "Evaluation report".
- **Safety, open points (2026-12-10):** facts kept from a review reach every
  later prompt, so a sentence from an organiser can become "knowledge" if the
  volunteer does not read carefully; past emails are untrusted text too;
  nothing checks an outgoing draft for things that must not leave (the
  key-box code, private phone numbers); everyone who can sign in has the same
  rights (no roles yet).
- **Mailbox password and sign-in (discussed 2026-12-10):**
  - The Kulturraum mailbox is one shared Hetzner account, used by a small
    core team of 3–4 people. Its password is stored once on the server, in
    `.env`, next to the OpenRouter key. Users never type it into the app: if
    they did, the app would still have to store it to read mail in the
    background, so the risk would be the same and the login could not tell
    the users apart (they all share one password).
  - Every user signs in to the app with their own name and password (stored
    as a hash, never as text). The API checks the sign-in on every request,
    not only the page. Without that, anyone who finds the address can read
    the emails. (Built 2026-12-23, see `app/auth.py`.) Still missing: recording
    who approved each reply, and roles. Before going live: replace the dummy
    user, use strong passwords, and limit repeated wrong sign-ins.
  - Rules for the mailbox password: never committed (`.env` is gitignored),
    never in the frontend (Vite copies `VITE_` variables into the page, where
    every visitor can read them), never in logs or traces (check what an
    observability tool records), never reachable by a model tool
    (`read_document` already accepts only known topic names).
  - A `.env` file is plain text. It is safe as long as nobody gets onto the
    server. Hosting at Hetzner does not make it safe by itself; the server's
    setup does. Before going live: HTTPS (for example Caddy in the Compose
    file); `.env` readable only by the app's user (`chmod 600`); SSH with keys only; firewall open only for HTTPS;
    automatic security updates; backups protected like the server itself,
    since they hold `.env` and the emails.
  - Start with reading and drafting only; add sending later. If Hetzner
    offers a separate password for the app on the same mailbox, use it (to
    check), so it can be revoked without changing the team's password.
  - Today: only one user (the developer), running locally, with a test
    Hetzner account that holds a few sample emails. No real data at risk yet.

## Notes for the course delivery (suggested, 2026-12-10)

Not decided yet; a summary of what matters for the review of the Sprint 3
project (`docs/135.md`).

- **Real mailbox: not needed for the review.** The review grades agent
  concepts (function calling, state, human in the loop, error handling,
  security), not a live mailbox. Keep the fake emails. `app/emails.py`
  (`load_emails`, `send_email`) is already the one place where an IMAP
  source would plug in; the docs should say so. A read-only fetch from the
  test Hetzner account, behind a setting, would be a bonus (hard task 5,
  external data source). Sending stays simulated.
- **RAG: optional.** The reference documents (about 30 KB) fit in the prompt,
  so loading them whole is the right choice; explaining why covers "knows
  when to use prompt engineering, RAG or agents". RAG pays off for the past
  emails, which keep growing: a search tool the checks can choose to call
  (agentic RAG, hard task 1), with the anonymised threads in
  `docs/KR_emails/` as a local test corpus. Built on the branch
  `rag-past-emails` (`check_past_emails`, see "Past emails (RAG)" above).
- **Bonus bar (2 medium + 1 hard) is close:** short-term memory (checkpointer),
  security guard, and learning from the volunteer's input are mostly done.
- **Priorities, in order:**
  1. Documentation: usage guide and 3–4 worked use cases (main core gap);
     be ready to explain agent types with this graph as the example (fixed
     workflow nodes, a router, tool-calling agents, plain-Python nodes).
  2. Observability with LangSmith or Langfuse (hard 2, little work).
  3. Token usage and cost per case (medium 1).
  4. Long-term memory with the LangGraph `Store`, for example an organiser
     profile across cases (medium 2, a sprint topic).
  5. Evaluation: triage accuracy against the hand-made categories of the 30
     anonymised threads, run locally, only the results committed (hard 3).
  6. Small ones: temperature and max tokens, a list of models, an LLM
     critique written up in the docs, a few pytest tests for the plain-Python
     logic (`detail_status`, `decide`).
- **Later, not for the course:** real sending, webmail sync, roles, plugin
  system, flyer, WordPress.
