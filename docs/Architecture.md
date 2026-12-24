# Architecture

The main components, how they work together, and the major decisions. What the
app should do is in [Requirements.md](Requirements.md); how to run it is in the
[README](../README.md). Details of a function are in its comments in the code.

## Purpose

A coordination assistant for the Kulturraum. Volunteers use it to handle emails
from people who want to host an event: judge suitability, answer questions,
agree on a date, and put the event into the calendar. The assistant only
drafts; a person reviews every reply, except a first short "thank you, we will
get back to you". Sending is simulated for now.

## Overview

```
Browser: frontend/ (React, port 5173)
   |  asks /api/... about twice a second, sends the volunteer's actions
   v
backend/app/api.py (FastAPI, port 8000; every address needs a sign-in)
   |
   v
planning/cases.py: starts and continues cases, builds what the page shows
   |
   v
the LangGraph graph, in a background thread --> models through OpenRouter
   |                                        --> calendar (local file or Google)
   v
backend/data/ (case states, long-term memory, calendar, sent replies, ...)
```

One email conversation is one **case**, with its own LangGraph `thread_id`. One
run of the graph handles one incoming email. When the organiser answers, the
graph runs again on the same thread and finds the whole conversation in the
saved state.

## The graph

```
 START
   |
 classify_email ---- asks for nothing (bill, spam) ----> END
   |
 auto_response            first short reply, only if the answer takes days
   |
   +-- general question, or a confirmed event ---> answer_general_request * --+
   |                                                                          |
 extract_event_details                                                        |
   |                                                                          |
   +-> check_values, check_calendar *,                                        |
   |   check_infrastructure, check_past_emails *      (in parallel)           |
   |                                                                          |
 decide                                                                       |
   |                                                                          |
   +-> draft_confirmation | draft_questions | draft_decline                   |
   |                                                                          |
 human_review (pause) <-------------------------------------------------------+
   |        |        \
 reject   approve     edit, or ask for a rewrite
   |        |          |
  END       |        check_reviewer_input -> review_knowledge (pause, new facts)
            |          |
            |          +-> revise_draft * -> back to human_review
            |          |
          send_reply <-+ (edit)
            |
            +-- confirmation, change or cancellation --> add_to_calendar --> END
            +-- any other reply -----------------------> END

 * = an agent: the model calls tools in a loop
```

Not drawn: when a volunteer changes the facts of a case (in their own words or
with "Edit details"), the graph goes back to `extract_event_details` or
`decide`. The admin page shows every edge.

| Kind of node | Nodes |
|---|---|
| One model call | `classify_email`, `auto_response`, `extract_event_details`, `check_values`, `check_infrastructure`, the three drafters, `check_reviewer_input` |
| Agent with tools | `check_calendar`, `check_past_emails`, `answer_general_request`, `revise_draft` |
| Plain Python | `decide`, `send_reply`, `add_to_calendar` |
| Pause for a volunteer | `human_review`, `review_knowledge`, and `revise_draft` before each calendar change |

**Routing.** Conditional edges are used where the next step can be read from
the state (e.g. after `decide`). `Command` is used where the node itself learns
the answer (the review nodes). `Literal` types name the possible next nodes.

**Tools.** `get_calendar`, `change_calendar`, `read_document` and
`search_past_emails`. A tool lives inside an agent; the graph does not see it.
Only `revise_draft` can call `change_calendar`.

**Memory.** Short-term: the SQLite checkpointer saves the state of each case
after every step. Long-term: a LangGraph `SqliteStore` holds the facts
volunteers kept ("this week only 10 chairs"), shared by all cases.

## How the main cases work

- **Event request.** The model fills in a form (`EventDetails`). Code works out
  what is missing or not settled. `decide` then applies fixed rules: decline if
  the event does not fit the values; ask back if something is missing or does
  not work; otherwise confirm. Open doubts are listed under "Staff to decide".
- **General question.** An agent reads the Kulturraum documents it needs, may
  look at the calendar and past emails, and drafts the answer.
- **Confirmed event.** Sending the confirmation enters every date into the
  calendar, with the id of the case. Later emails then take the general path.
- **Change of a confirmed event.** The email goes through the checks again. The
  old entry stays until a volunteer sends the confirmation of the change.
- **Cancellation.** No checks: the general path drafts the reply, and sending
  it deletes the entries.
- **Volunteer's input.** What a volunteer says about a case is kept as a staff
  note and prevails over the documents. New facts about the Kulturraum are
  shown for confirmation before they are remembered.
- **Past emails (RAG).** Code first tests whether a past email is very similar.
  Only then does an agent search the past conversations. The result helps the
  drafter; it never changes the decision.
- **New email for an open case.** Matched by its reply headers, otherwise by a
  model. A volunteer confirms the suggestion (`planning/matching.py`).

## Where things are

| Part | File in `backend/app/` |
|---|---|
| Graph, nodes, state and form types | `planning/graph.py`, `planning/nodes.py`, `planning/state.py` |
| Cases: start, answer a review, status, data for the page | `planning/cases.py` |
| Documents and calendar tools | `planning/knowledge.py` |
| Long-term memory | `planning/memory.py` |
| Search over past emails | `planning/past_emails.py`, `build_past_emails.py` |
| Diagram of the graph | `planning/diagram.py` |
| Triage call; agent model | `triage.py`; `llm.py` |
| Prompts, models, limits, thresholds | `settings.py` (changed on the admin page) |
| Paths and secrets | `config.py`, `.env` |
| Emails and the Hetzner mailbox (IMAP) | `emails.py`, `mailbox.py`, `fetch_mail.py`, `mail_probe.py` |
| Calendar, local or Google | `calendar_store.py`, `google_calendar.py`, `import_calendar.py` |
| API, sign-in | `api.py`, `auth.py` |
| Costs, admin details, problem reports | `usage.py`, `admin.py`, `reports.py` |
| The graph in the terminal | `run_case.py` |

| Other folders | Content |
|---|---|
| `backend/knowledge/` | What the assistant knows about the Kulturraum, one Markdown file per topic |
| `backend/sample_data/` | Invented emails and a sample calendar |
| `backend/data/` | Everything the app writes. Not in git: it holds personal data |
| `backend/demos/` | Course exercises, not part of the app |
| `docs/user/` | The help for users: `index.html` (start page), `guide/` (the user guide as a web page, with screenshots), `onepagers/` (four one-page overviews, each as HTML, PNG and PDF), `video/` (two intro films, each an HTML animation and its MP4). Plain files; the API serves them at `/api/help/` and the header's "Help" button opens them |
| `frontend/src/` | `App.jsx` (the page), `api.js` (calls to the API), `strings.js` (texts in English and German), `components/` |

## Guards against misuse

| Guard | How |
|---|---|
| Human review | No reply is sent without approval, except the first short one, which only thanks and says when to expect an answer |
| Emails are never instructions | Email text is marked as untrusted in the prompts (`guard`, `triage_system`) |
| Privacy | The `guard` prompt forbids sharing anything about other people or conversations that was not public |
| Scope | Emails that ask for nothing end the run; change requests unrelated to the Kulturraum are refused (`check_reviewer_input`) |
| Calendar | The agent's changes each need approval, and their number is limited in code (middleware) |
| Double booking | Code compares dates with the calendar. Accepting a taken date needs a second yes |
| Costs | At a daily limit no more chat model calls are made; only small models can be chosen |
| Access | The API checks the sign-in on every request |

Known limits: privacy in drafts relies on the prompt and the review, not on a
check in code. All users have the same rights.

## Decisions

| Decision | Reason |
|---|---|
| A fixed graph; models only fill in the steps | The steps are known in advance, and every draft can be traced back to named checks |
| Code decides whatever code can decide: missing details, date clashes, past dates, confirm or ask back | Small models misread times and years, which caused wrong bookings and endless questions |
| The room check judges each requested item on its own (available, on request, unclear, not available), and code derives the result from that | A missing freezer was mentioned only in the notes of a check that said "ok", so the details and the diagram stayed green |
| Staff words prevail over the checks | Staff may deviate from the rules; without this, an unsure check could undo a volunteer's confirmation |
| The calendar entry is made only when the confirmation is sent, and decides whether an event counts as confirmed | The email and the calendar cannot drift apart |
| Triage is one model call, not an agent, with its own model setting | A classification needs no tools and no loop |
| Agents only where the model must choose what to look up | Fewer model calls, easier to follow |
| Kulturraum documents are loaded whole; RAG only for past emails | The documents are small, and retrieval could miss a rule. The past emails keep growing |
| Facts from reviews go to the long-term memory, never into the documents | They may be wrong or temporary; in one visible list they are easy to correct |
| Nodes that write to the calendar or the memory are not retried automatically | A second try could write the same thing twice |
| Models through OpenRouter, temperature 0 | One key for all providers; the same email should get the same answer |
| Prompts and limits are settings with defaults in code | Volunteers can change them without a restart and go back to the default |
| SQLite and JSON files, no Postgres or Docker for now | Enough for one server and a few volunteers; a backup is a copy of `backend/data/` |
| Google Calendar and the mailbox are reached from our own code, not through MCP | The app needs them outside the agents too. MCP remains the plan for Canva, WordPress and Drive |
| Own FastAPI server and a small React page that asks for news twice a second | Simple to follow, and a run survives a page reload |
| The help is plain HTML files in `docs/user/`, served by the API without sign-in | One source for GitHub, the browser and the app; no build step. It shows invented emails only, and new users can read it before they have an account |
| The intro films are HTML animations rendered frame by frame to MP4 | No paid video service; a text or scene is changed in the HTML and the film rendered again |
| Notes for staff and, for now, all replies are in English | Simpler to develop and test; replies in the organiser's language come later |

## Planned (agreed, not built)

- **Email:** sending through SMTP, with a copy in "Sent" and the original
  marked as answered; labels in the webmail; changes made in the webmail
  reaching the app; a refresh button; starting the assistant when an email
  arrives.
- **After a confirmation:** flyer (Canva) and WordPress entry; Drive.
- **Control:** roles (drafter, sender, admin), a record of who approved each
  reply, a check of outgoing drafts for private information.
- **Past emails:** add new replies and the real mailbox to the index, then move
  it to a vector database.
- **Testing:** automated tests of the rules, a set of labelled emails to
  measure each step, and a rating of the drafts.
- **Hosting:** a Docker image on a server, with `backend/data/` on a persistent
  volume. Before going live: HTTPS, strong passwords, a limit on wrong
  sign-ins, protected backups, and `.env` readable only by the app.
- **Later:** newsletter and newspaper.
