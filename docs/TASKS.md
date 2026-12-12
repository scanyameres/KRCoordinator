# Tasks

Status of the core and optional tasks from [135.md](135.md).
Legend: ✅ done · 🟡 partly done · ⬜ not started

## Task requirements

1. 🟡 **Agent Purpose**
   - Done: purpose, usefulness and target users described in `docs/Architecture.md` ("Purpose") and `CLAUDE.md` ("Functionality").
   - Done: user-facing versions: a one-page pitch (`docs/user/Pitch.md`) and a short overview of the functions (`docs/user/Overview.md`), linked from `README.md`.
   - Missing: nothing for the code; be ready to say it in the review (problem, users, why an agent).
2. 🟡 **Core Functionality**
   - Done: email triage by kind of request (`backend/app/triage.py`, `classify_conversation`), as the first node of the graph (`planning/nodes.py`, `classify_email`, `route_by_category`) and from the terminal (`backend/app/run_triage.py`, `main`).
   - Done: the event-planning graph (`backend/app/planning/graph.py`, `build_graph`): first short reply, sent automatically when triage finds the answer will take some days (`triage.py`, `TriageResult.needs_time`; `planning/nodes.py`, `auto_response`), parallel checks (values, calendar, infrastructure; a fourth is listed below), decision, draft, human review with approve / edit / revise / reject (`backend/app/planning/nodes.py`), a confirmed event is added to the calendar and ends the planning (`add_to_calendar`, `classify_email`), the volunteer's change request can also change the calendar (`revise_draft`, tool `change_calendar`), follow-up emails on the same case, used from the terminal (`backend/app/run_case.py`, `main`). Invented emails; the calendar starts from the real Kulturraum events of December 2026 to February 2027 (`backend/sample_data/sample_calendar.json`).
   - Done: emails that are not event requests are answered by an agent that reads the documents it needs (`planning/nodes.py`, `answer_general_request`; `planning/knowledge.py`, `read_document`).
   - Done: an approved reply is "sent": stored and added to the conversation (`planning/nodes.py`, `send_reply`; `app/emails.py`, `send_email`). Sending is simulated.
   - Done: event details collected into a fixed form; code works out which are confirmed, in discussion or missing (`planning/nodes.py`, `extract_event_details`; `planning/state.py`, `missing_details`, `detail_status`); missing details the draft asks for are shown as "missing – asked in draft" (`planning/cases.py`, `case_view`). Expected people is optional; a date without a year is the next such day, and the sender's address is the contact (`app/settings.py`, `extract_system`). The room check only holds up a confirmation above 40 standing or 25 seated, never for equipment on request or house rules (`infrastructure_task`; `knowledge/learned_information.md`, "Room and capacity"); tested on 2026-12-12: the reading, the repair café and the seed swap evening each reach a confirmation and the calendar. Drafts are in English for now (`draft_system`). Re-check after every volunteer input that changes the case: staff notes prevail over the documents, details, checks and decision run again, the volunteer's text is kept, a warning lists facts used only for this case, and the draft says whether sending adds the event to the calendar (`planning/nodes.py`, `continue_review`, `route_after_revision`, `route_by_decision`; `KnowledgeNotes.changes_case`; `DraftReview.jsx`); tested on 2026-12-12 with a rewrite request, an overruled overlap, the volunteer's own version and a fact kept only for the case. Sent replies saved safely when several cases send at once (`emails.py`, `_sent_lock`). Events with several dates (parts or a finite regular series): every date checked, one calendar entry per date, each cancellable on its own (`state.py`, `further_sessions`, `all_sessions`; `nodes.py`, `add_to_calendar`; `calendar_store.events_of_case`). "Staff to decide" list (`nodes.py`, `staff_reasons`; marker and filter in `EmailList.jsx`; box in `CaseInfo.jsx`) and tentative holds of requests in planning (`cases.py`, `tentative_holds`; orange in `CalendarPreview.jsx`; shown to the models by `get_calendar`); tested on 2026-12-12 with a two-part weekend, two Saturdays hitting a held date, a monthly series with a taken date and one cancelled date, and an open-ended series extended past 6 months. Missing: a notification to staff outside the app (e.g. an email), once the real mailbox is connected. Details a check rules out (e.g. a taken date) are red with "doesn't work" (`planning/state.py`, `CheckResult.rejected_details`, `detail_status`; `planning/nodes.py`, `rejected_details`).
   - Done: an email that continues a case although written as a new email: the model suggests the case (`planning/matching.py`, `find_related_case`), the volunteer adds it (`planning/cases.py`, `attach_email`).
   - Done: facts in the volunteer's review input are checked and kept, edited or cancelled before the reply is sent (`planning/nodes.py`, `check_reviewer_input`, `review_knowledge`); kept facts go to the temporary information, with an optional end date (`planning/knowledge.py`, `add_staff_fact`, `load_info`); disagreements between documents reported by the checks (`planning/state.py`, `CheckResult.conflicts`; `nodes.py`, `decide`).
   - Done: a fourth check searches the Kulturraum's past email conversations (RAG) for similar events, past problems, how the team decided, and an earlier reply the draft can build on (`planning/nodes.py`, `check_past_emails`; `planning/past_emails.py`); the general path can use the same search (`answer_general_request`). Needs the index, built once with `uv run python -m app.build_past_emails`; skipped without it.
   - Missing: starting the graph automatically when an email arrives (postponed on purpose: a volunteer starts each email by hand), really sending email, modifications and cancellations asked for by the organiser (a volunteer can change the calendar, the agent does not do it on an email's word), flyer, a synced calendar (it is a local file, `backend/app/calendar_store.py`, filled once from the real Google calendar; its iCal address is saved as `CALENDAR_ICAL_URL` in `backend/app/config.py` for a later sync). The communications flow (newsletter, newspaper) is future work, not part of the first delivery (`docs/Requirements.md`, "Future work").
3. 🟡 **User Interface**
   - Done: web interface (`frontend/src/App.jsx`) on top of the API (`backend/app/api.py`): email list with case status (`EmailList.jsx`), conversation and draft review (`CasePanel.jsx`, `DraftReview.jsx`), review of facts from the volunteer's input (`KnowledgeReview.jsx`), suggestion of a related case (`RelatedCase.jsx`), list of temporary information, editable (`TemporaryInfo.jsx`), warning when sources disagree (`CaseInfo.jsx`), kind of request, event details coloured by status, checks (two lines, the rest behind "Expand") and steps (`CaseInfo.jsx`), calendar preview, editable (`CalendarPreview.jsx`), live diagram of the graph (`GraphDiagram.jsx`, drawn by `CompactDrawing.jsx`), bars to drag between the panels and to widen or narrow the side columns (`Layout.jsx`, `SplitColumn` and `ResizableSide`), an admin page with the whole graph and the settings (`AdminPage.jsx`), the Kulturraum documents editable after two warnings, with the old text kept, plus a read-only summary of the search index (`DocumentsSection.jsx`; `planning/knowledge.py`, `save_document`; `planning/past_emails.py`, `index_summary`), "Report a problem" and "Share a suggestion" buttons on both pages that save a snapshot for offline review (`ReportProblem.jsx`; `app/reports.py`, `save_report`), English and German (`strings.js`).
   - Done: Kulturraum look: logo and a green palette defined once as CSS variables (`frontend/src/styles.css`, `:root`; `frontend/design/palette.txt`); the emails column can be made wider by dragging (`Layout.jsx`, `ResizableSide`). In the conversation, the organiser's messages show a round icon with the sender's initials and the Kulturraum's replies the small logo (`CasePanel.jsx`, `initials`).
   - Done: filters above the email list: search over subject and sender, and a status filter (all, to do, unread, waiting for review, done), with a line saying how many emails are hidden (`EmailList.jsx`, `FILTERS`, `matchesSearch`).
   - Done: tried by a Kulturraum volunteer (2026-12-09, about 30 minutes of clicking through the app); much of the feedback has been built in since.
   - Missing: sign-in. The screen for newsletter and newspaper is future work.
4. 🟡 **Technical Implementation**
   - Done: readable errors for a missing key (`triage.py`, `build_triage_model`; `llm.py`, `get_model`) and an unreachable database (`db.py`, `connect`); one failing email does not stop the others (`run_triage.py`, `main`).
   - Done: LangGraph state with reducers (`planning/state.py`, `CaseState`), conditional edge and `Command` routing, model nodes retried up to three times (`planning/graph.py`, `build_graph`), tool errors returned to the model as text (`planning/knowledge.py`, `get_calendar`), a failed run keeps the saved case (`run_case.py`, `run`).
   - Done: API server (`backend/app/api.py`); actions that do not fit the case status are refused with a clear message (`planning/cases.py`, `_require`); the graph runs in the background and reports its progress (`planning/cases.py`, `launch`).
   - Done: real-world email input from the Hetzner mailbox over IMAP (`backend/app/mailbox.py`, `fetch_inbox`), chosen with `MAIL_SOURCE` and copied into `backend/data/inbox.json` (`backend/app/emails.py`, `load_emails`, `refresh_inbox`; script `backend/app/fetch_mail.py`); read-only check of the server (`backend/app/mail_probe.py`); opening an email or starting a case marks it as read, "Start over" as unread, and the list shows read/unread (`emails.py`, `mark_read`; `api.py`, `read_email`; `planning/cases.py`, `start`, `attach_email`, `reset`; `EmailList.jsx`).
   - Missing: labels or folders in the webmail, answered flag and copy in "Sent", changes made in the webmail reaching the app, a refresh button; see `docs/Architecture.md`, "Planned".
5. 🟡 **Documentation**
   - Done: how to run all three blocks (`README.md`); components and decisions (`docs/Architecture.md`).
   - Done: usage guide with the screen, the everyday workflow, worked examples on all twelve sample emails, checked against real runs on 2026-12-12, the admin page and what to do when something goes wrong (`docs/user/UserGuide.md`).
   - Missing: screenshots in the guide; a short, reviewer-friendly summary of the main technical decisions (today they are spread over `docs/Architecture.md`, "Decisions", which is long).

## Optional tasks

### Easy

1. ⬜ **LLM critique of the solution** (usability, security, prompt engineering)
   - Missing: everything.
2. ⬜ **Agent personality**
   - Missing: everything.
3. 🟡 **User can choose from a list of LLMs**
   - Done: the triage model and the agent model are set on the admin page (`frontend/src/components/AdminPage.jsx`; `backend/app/settings.py`, `triage_model`, `agent_model`; used in `llm.py`, `get_model`, and `triage.py`, `build_triage_model`).
   - Done: the models are chosen from dropdown lists of OpenRouter models that support tools and structured output (`backend/app/settings.py`, `CHAT_MODELS`, `EMBEDDING_MODELS`, type `choice`).
   - Missing: the choice is for the whole app, on the admin page, not per user; the listed models other than the default have not been run through the graph.
4. 🟡 **Model settings as sliders/fields** (temperature, max tokens, ...)
   - Done: fields on the admin page for attempts per step, the step limit of an agent, days per calendar lookup, characters per message when matching, emails copied from the mailbox, past conversations per search, the confidence threshold and the similarity needed for the past-emails check, the embedding model, and every prompt (`AdminPage.jsx`; `backend/app/settings.py`, `SETTINGS`, checked by `save`). Each setting is one line; its explanation opens with a (?) button and a prompt with "Expand" (`AdminPage.jsx`, `SettingField`). Read-only backend details on the same page: status and storage, and the prompts, settings, documents and tools of the node clicked in the diagram (`backend/app/admin.py`, `NODES`, `system_status`; `GET /api/system`).
   - Done: every limit has a realistic range, shown next to its field; the groups of settings fold; the settings panel can be made wider by dragging.
   - Missing: temperature and max tokens.
5. ⬜ **Interactive help feature**
   - Missing: everything.

### Medium

1. 🟡 **Token usage and costs**
   - Done: every model call is counted with its tokens and the cost OpenRouter reports, per day and broken down by graph step and model (`backend/app/usage.py`, `UsageTracker`, a LangChain callback attached in `llm.py` and `triage.py`); the embedding calls of the past-emails search are counted too (`planning/past_emails.py`, `CountedEmbeddings`). Shown on the admin page for today, the last 7 days and in total (`frontend/src/components/Costs.jsx`; `GET /api/usage`, `usage.summary`).
   - Done: a daily cost limit across the whole app (setting `daily_cost_limit`, default $1): new work is refused (`planning/cases.py`, `launch`) and a running agent is stopped at its next model call (`usage.py`, `CostLimitReached`; not retried, `planning/graph.py`, `_worth_retrying`).
   - Missing: cost per case or per user; a history view (older days are stored but not shown).
2. 🟡 **Long-term or short-term memory**
   - Done: short-term memory per case: the state is saved after every step with the SQLite checkpointer under the case's `thread_id` and survives a restart (`planning/graph.py`, `build_graph`).
   - Missing: long-term memory across cases (for example what is known about an organiser); Postgres instead of SQLite.
3. ⬜ **One more function tool calling an external API**
   - Groundwork: four tools. Three are local (`planning/knowledge.py`): `get_calendar` and `change_calendar` over the local calendar file, used by the agents in `check_calendar`, `answer_general_request` and `revise_draft`, and `read_document` over the Kulturraum documents. The fourth, `search_past_emails` (`planning/past_emails.py`), calls the embedding model through OpenRouter for every search.
   - Missing: a tool that calls a real external service. Candidates: calendar, WordPress.
4. ⬜ **User authentication and personalisation**
   - Groundwork (hidden for now, `LOGIN_ENABLED` in `App.jsx`): demo sign-in page; the name is shown in the header, with sign-out (`frontend/src/components/Login.jsx`; `App.jsx`, `signIn`, `signOut`). Nothing is checked.
   - Missing: password check and sessions in the API, roles (drafter, sender, admin), personal settings.
5. ⬜ **Feedback loop with response ratings**
   - Done (a first step): "Report a problem" (comment optional) and "Share a suggestion" (comment required) save a snapshot of the case and the app as a JSON file, to `backend/data/reports` and `backend/data/reports/suggestions` (`app/reports.py`, `save_report`; `ReportProblem.jsx`, `kind`). The admin page counts both (`count_reports`, `count_suggestions`).
   - Missing: ratings of single replies, a view of the reports and suggestions in the app, a notification when one arrives.
6. ⬜ **Five tools, UI to enable/disable them, plugin system**
   - Groundwork: four tools exist (see task 3); the admin page shows which node uses which tool (`backend/app/admin.py`, `NODES`).
   - Missing: a fifth tool, switching tools on and off, a plugin system.
7. ⬜ **Multi-model support**
   - Groundwork: two models, one for triage and one for every other step, set on the admin page (`backend/app/settings.py`).
   - Missing: selection per user or per step.
8. 🟡 **Security guard; developer settings separate from user experience**
   - Done: email text is passed as untrusted content in `<email>` tags (`backend/app/settings.py`, prompt `triage_system`; `backend/app/triage.py`, `classify_email`); keys live in `.env`, away from users; models, limits and prompts are on a separate admin page (`AdminPage.jsx`), apart from the daily work.
   - Done: the same guard in every prompt of the graph (`backend/app/settings.py`, prompt `guard`, added in `planning/nodes.py`); no reply joins the conversation without a volunteer's approval (`planning/nodes.py`, `human_review`). The one email sent without review is the first short reply, whose prompt forbids repeating or assessing the email's content.
   - Done: a volunteer's change request is checked for scope: one that has nothing to do with the email or the Kulturraum is not carried out (`planning/nodes.py`, `check_reviewer_input`; `planning/state.py`, `KnowledgeNotes.off_topic`); middleware limits the calendar changes per request (`nodes.py`, `revise_draft`, `ToolCallLimitMiddleware`; setting `calendar_changes_per_request`).
   - Done: scope check on incoming emails: payment confirmations, bills, newsletters and spam are sorted as `not_relevant` and the run ends right after triage, with no reply and no draft; the case shows as "ignored" (`backend/app/triage.py`, `TriageResult`; `planning/nodes.py`, `classify_email`, `route_after_triage`; `frontend/src/components/CasePanel.jsx`).
   - Done: privacy rule in the `guard` prompt: only what was public anyway (which events, when, who organised them) may be shared; no contact details, costs, personal circumstances or how an event was organised (`backend/app/settings.py`, prompt `guard`). All guards are listed in `docs/Architecture.md`, "Guards against misuse".
   - Missing: permission middleware (who may approve); a check of outgoing drafts for secrets or private information; see `docs/Architecture.md`, "Planned".

### Hard

1. 🟡 **Agentic RAG**
   - Done: the check first tests in code whether a past email is very similar (`planning/past_emails.py`, `best_match`; threshold `past_email_similarity` on the admin page) and only then runs its agent; otherwise it shows "not needed" with the best score.
   - Done: search over the 30 anonymised past conversations (112 emails): one document per email, embedded through OpenRouter (`embedding_model` setting) into LangChain's `InMemoryVectorStore`, saved to `backend/data/past_emails_index.json` (`planning/past_emails.py`, `build_index`; runner `app/build_past_emails.py`). The tool `search_past_emails` (query, optional sender) returns whole conversations (small-to-big). Two agents decide themselves when and what to search: `check_past_emails` (similar cases, past problems, precedent for the values, a reply to build on; `PastEmailsCheck` in `planning/state.py`) and `answer_general_request`. The earlier reply's exact text is fetched by code (`reply_text`) and given to the drafters (`nodes.py`, `past_emails_text`). Shown in the interface (`CaseInfo.jsx`, `PastEmails`), the diagram and the admin page.
   - Done on purpose without RAG: the Kulturraum documents (about 30 KB) are loaded whole; each check gets its fixed set (`app/settings.py`, `VALUES_DOCS` etc.), the general agent picks files with `read_document`.
   - Missing: tested with the real embedding model only by the developer (the automated test used a fake one); adding newly sent replies and the real mailbox to the index; pgvector instead of the JSON file; an evaluation of the retrieval.
2. ⬜ **LLM observability** (LangSmith, Langfuse, ...)
   - Missing: everything.
3. ⬜ **Evaluation report** (Ragas or DeepEval)
   - Missing: everything.
4. 🟡 **Agent that learns from user feedback**
   - Done: the volunteer's edits and change requests are checked for new, temporary or contradicting facts (`planning/nodes.py`, `check_reviewer_input`); the volunteer keeps, edits or cancels each one (`review_knowledge`, `KnowledgeReview.jsx`), and kept facts are stored in `backend/knowledge/temporary_information.md`, with an optional end date (`planning/knowledge.py`, `add_staff_fact`); the staff remove them there. `learned_information.md` is edited by hand only. Every check reads both files.
   - Missing: learning from the organisers' replies; a page to correct or remove stored facts (for now by editing the files).
5. 🟡 **Integration with external data sources**
   - Done: the Hetzner mailbox is read over IMAP and its read/unread flags are set from the app (`backend/app/mailbox.py`).
   - Missing: sending through SMTP, labels in the mailbox, calendar, Drive.
