# Requirements

What the Kulturraum assistant should do, from the point of view of its users.
How it is built is described in [Architecture.md](Architecture.md); what is
done so far is in [TASKS.md](TASKS.md).

## Functionality

The solution serves as coordination assistant for the Kulturraum, a non-profit cultural space ran by volunteers, where events can be hosted for free. These events have to be open to anyone, and aligned with the values of the organisation (respect, inclusion, community).

- A RAG with previous emails is available for consultation, in order to assess the suitability of a newly proposed event.
- For now, automation can only be done internally, so the outputs are drafts (emails, events, flyers, ...). Humans will still review each artifact before sending or publishing.

There are two major flows: emailing (for event planning), and communications. The first delivery covers emailing; communications (newsletter, newspaper) is future work, see the end of this file.

### Emailing

The GUI shows a list of received emails. When a new email arrives (from Hetzner), a small agent (jev?) or defined tool decides if it is related to someone who wants to host an event, or related to any other topic (typically general questions, donations, participation, ...).

The Hetzner webmail and the app must not contradict each other, since some volunteers will keep using the webmail:

- Reading emails into the app does not mark them as read. When a volunteer opens an email in the app or starts the assistant on it, it becomes read, also in the webmail; "Start over" makes it unread again. The emails list shows unread emails with a bold subject and a dot, and emails read in the webmail as read. (Built.)
- A reply sent through the app shows as answered and appears in "Sent".
- Every email is labelled with one category: "Event Organisers", "Participants", "Finances", "Administration", "Receipts" or "Others". Short emails that probably have a quick or urgent answer get a second label, "Quick". The labels are visible in the webmail, preferably as labels; the category may be a folder if labels are not possible, but "Quick" is always a label.
- The short first reply ("we will get back to you") is sent automatically, without review, once per conversation. Not every email gets one: the triage decides whether the answer will take the team some days (an event request, money, an offer to volunteer, a complaint: anything a person must decide or act on first). A question the Kulturraum documents answer (room, equipment, accessibility, opening hours, taking part in an event, flyers) gets no first reply, even if the answer needs looking up; its answer is the first reply. The diagram shows a green "Sent" on the step once the reply has gone out. (Sending is still simulated.)
- What volunteers do in the webmail (read, move, delete) is reflected in the app.
- Emails that ask the Kulturraum for nothing (payment confirmations, bills of its own purchases, newsletters, advertising, spam) are ignored: no first reply and no draft. The case shows as "ignored" with the reason, and volunteers deal with it outside the tool. When unsure, the assistant treats an email as a real request. (Built.)
- Replies never share private information about other people, conversations or events. What was public anyway may be shared (which events took place, when, who organised them); contact details, costs, payments, personal circumstances and how an event was organised (time spent, number of emails, problems) may not. (Built, as a rule in the prompts.)
Our focus is event planning. When a human opens the app, they will most likely select an email flagged as "event planning" and the email and its context will be fed to the conversation. This can start the flow:

0. The agent first decides what the email is about. Only a request to host an event goes through steps 2 to 4. For anything else (donations, participation, accessibility, general questions) the agent finds out what is asked, reads the Kulturraum documents it needs, and drafts an answer; the draft is marked as uncertain when a person should decide.
1. The agent drafts an early response to the sender, thanking them for their message and saying that the team will come back within a few days. It is personalised, but does not assume that the email is about an event.
2. An agent reviews the suitability of the event, based on content, target audience, and who the organiser is (values can be checked, RAG with past emails, calendar with similar events...)
3. The agent analyses if there are other questions (room availability, calendar, infrastructure, ...), and answers them accordingly based on the info in the RAG (emails, room info, etc).
4. The agent generates a draft answer, based on the outcome of 2 and 3. Drafts are polite and structured; with senders who write informally or have written before, a friendly phrase and their form of address are welcome. Should we ask questions back? Are there challenges? The draft shall also be flagged if it is "ready" or if the agent was uncertain about the output. If all the information for the event is perfectly fine, answer as described in step 7.
5. Human intervention: potentially edit draft and send email. The sent reply is added to the conversation and stored. (Sending is simulated for now: the reply is only stored. The early response of step 1 is not kept in the conversation.) Instead of editing the text, the volunteer can also tell the agent what to change and get a new draft; while the agent rewrites, nothing can be sent. In the same text field the volunteer can tell the agent to add, change or delete an event in the calendar (a few events per request). A request that has nothing to do with the email or the Kulturraum (advice on investments, private information, general questions) is not carried out, and the volunteer is told so.

Eventually, answers will come back from the organiser and will be shown as any other email in the GUI. When the user decides that the agent should work on it,

6. Again, the agent reviews if the event is suitable and if all necessary information is given, and repeats steps 2,3,4 if necessary.
7. If all the information is ready and correct and calendar is agreed, confirm and send the participation documents "Terms and conditions" (the usage agreement, *Nutzungsvereinbarung*) and "Organizer form" (the event request form, *Datenblatt für Veranstaltungsanmeldungen*). Together they hold the mandatory information about the event; the organiser fills them in, signs, and returns them. The confirmed event is added to the calendar, and the planning ends there. The conversation may continue: later emails are answered without checking or confirming the event again, unless they ask to change the event (point 9).
8. Create flyer on if necessary; add event in iCal and Wordpress if necessary

An organiser may also write a new email instead of answering. Before a new
case is started, the assistant suggests whether the email continues an open
case; it must not rely on the subject or the sender alone, since one person
may organise several similar events. An email written with "Reply" names the
emails it answers in its headers; such a reply is matched to its case without
guessing. The volunteer confirms the suggestion.
If the email looks like a new conversation, no other conversation is offered
or pre-selected; the volunteer can still ask for the list of open ones.

When a volunteer edits a draft or asks for a rewrite, their words may contain
information about the Kulturraum. Before the reply is sent, the assistant
lists it, and the volunteer chooses Keep, Edit or Cancel for each item:

- every kept fact goes to the visible list of temporary information, with an
  end date if one is known ("this week only 10 chairs", "closed in January"),
  and is ignored after that day. A fact without an end date stays until the
  staff remove it from the list;
- whether the room is free on a certain day is never such a fact: the calendar
  says it;
- nothing typed in the interface changes the Kulturraum documents. A fact
  meant to last is written into the documents by hand, then removed from the
  list, so that wrong facts cannot hide in the documents;
- information that contradicts the documents ("we have no chairs") is shown
  as a warning with the document's text: is it a permanent change, a
  temporary exception, or a mistake (then back to the draft)?
- the temporary information is kept by the app, outside the documents and
  outside the code repository, and survives a restart. Volunteers read it as
  plain text and can edit, add and remove facts in the interface.

When a rewrite request asks for a calendar change ("the Sprachcafé on the 21st
is cancelled, delete it"), the assistant changes nothing on its own: it shows
each change it wants to make (add, change or delete, with the event's date,
time and title), and the volunteer approves or rejects each one, optionally
with a reason. Only approved changes are made; then the draft is finished.

If two documents disagree on something that matters for a case, the assistant
does not rely on either, marks the draft as uncertain and shows a warning.

Alternatively, for an existing event there can also be modifications:

9. Request to modify text, flyer, date, etc. (Built for the event details: date, time, further dates, number of people, equipment, title.) The new details are read and checked like a new request. The old booking stays valid, and the case says so, until a volunteer presses "Move event and send" (or "Confirm change and send" if the date stays); before that, the draft shows what will change in the calendar. The same entry is then moved, and the event details show the new values. If the new date is taken, the draft offers others. If the organiser withdraws the wish, the confirmed details come back.
10. Request to cancel a scheduled event, or to withdraw a request still in planning. (Built.) The assistant drafts the confirmation of the cancellation; "Cancel event and send" sends it and deletes the event from the calendar. The case then shows "event cancelled".

The button always says what happens: "Confirm event and send", "Move event and send", "Confirm change and send" (e.g. more people), "Cancel event and send". Each has a second button that sends the text only.


## Interface

- The app is only usable after signing in with a user name and a password.
  Before that, the page shows the diagram (without its buttons) and, in the
  centre below it, the sign-in form. To the left of the form is the
  one-minute intro film, with a "Learn more about the tool" button below it
  that opens the help pages. Everything else is blurred, holds no
  readable information and cannot be clicked. No email or other content is
  sent to the browser before the sign-in. "Sign out" in the header locks the
  page again. All users have the same rights for now. (Built.)
- Until the sign-in, the diagram plays a show: one event request passes
  through all its steps in green, from the first email to the calendar, in 10
  seconds (3 of them at the human review), then starts over. It follows the
  real flow: read feedback, confirm facts, rewrite, back to the review, send. It stays still
  for users whose computer is set to "reduce motion". (Built.)
- Above the emails list, a search field (subject or sender) and a status
  filter: all, to do (new, error, waiting for review), unread, waiting for
  review, done (replied, confirmed, handled manually, ignored). The filters
  only hide emails; a line says how many are hidden, with "Show all".
- The emails are on the left and the case information on the right, both
  using the whole height. The diagram and the conversation share the centre; the diagram fills the
  width of the centre.
- The widths of the emails column and of the case-information column can be
  changed by dragging the bar at their inner edge. Neither can be hidden: at
  their narrowest (the same for both) they still show their content.
- Between the diagram and the conversation, a bar can be dragged up or down
  to change the sizes.
- The temporary information is only as high as its content, never more than
  a quarter of the emails column (longer lists scroll); the emails get the
  rest. When empty it only shows "Nothing at the moment".
  The diagram grows and shrinks with its panel.
- The selected email (case) shows the full list of event details as short
  values, each coloured by its status: confirmed (green), in discussion
  (orange) or missing (red). A missing detail that the draft already asks
  for reads "missing – asked in draft" and stays red. Orange only when the
  organiser gave a value that is not settled (vague, alternatives, "to be
  confirmed"); our question alone does not make it orange. A value the
  organiser proposed that does not work (e.g. a date that is taken) is red
  with "doesn't work": there is no agreed value yet. In case of doubt, red.
- Mandatory event details: title, description, organiser name and contact,
  date, start and end time. The organiser's contact is the sender's email
  address unless they give another. A date without a year is the next such
  day (events are planned at short notice): "18 February" written in
  December means next February, never a missing date. The event is assumed
  open to everyone and free unless the organiser says otherwise, so the
  assistant never asks about it.
- The number of expected people is nice to know, not required. Up to 40
  people standing or 25 seated the room works for any event; above that
  staff decide, not the organiser: the draft is marked uncertain for the
  volunteer. The number is shown as a plain value, never "in discussion".
- Staff words prevail. Whatever a volunteer says about a case (in a rewrite
  request or in their own version of the reply: "35 people is fine", "the
  overlap is fine", "confirm it") is kept as a note on the case, and the checks
  run again with it, so the decision follows. A confirmation the volunteer asks
  for or writes therefore goes into the calendar after sending, even if a
  check still has doubts. Wording-only requests ("shorter") do not re-run
  the checks.
  The note stays for the rest of the case, also when the fact was marked
  "Only for this case": a number of people staff allowed is not flagged
  "Staff to decide" again in later rounds, unless the organiser now expects
  more people than staff allowed.
- Every case shows the overall status of its event, also while the
  conversation goes on: "event confirmed", or "confirmed by staff" when a
  volunteer's decision confirmed it although a check still had doubts.
- A reply never asks the organiser to confirm again what they already
  said. An organiser's plain "ok, thanks" after the confirmation gets a
  short friendly answer, not new questions.
- Before sending, the volunteer is warned about facts from their input that
  are used for this case but not stored as temporary information, and is told
  whether sending puts the event into the calendar.
- An event can have several dates: one event in a few parts (two Saturdays,
  Saturday evening and Sunday morning) or a regular series (monthly, every
  Wednesday). Nothing is open-ended: without an end date the organiser is
  asked until when. Every date is checked and must be free before the event
  is confirmed; after sending, each date becomes its own calendar entry, which
  can be moved or cancelled on its own.
- Staff approve every event in the end. The case shows "Staff to decide" (and
  the email list a marker and a filter) for: a regular series, dates more than
  6 months ahead (a setting), more people than 40 standing / 25 seated, more
  dates than the event request form allows, a date held by another request in
  planning, and facts used only for this case. These are flagged, not refused.
  Also flagged: a check that is not sure, a later email that disagrees with a
  detail staff set, and an organiser asked back twice (a setting) already.
- Staff can end any open point without typing to the assistant, in one
  place: "Edit details" in the right column. There they set details agreed
  outside the emails (e.g. on the phone; they count as settled and always
  hold) and tick the doubts that are fine (a point under "Staff to decide",
  a check, or a detail in discussion or ruled out). The assistant then
  writes a new draft; nothing is sent. A new email from the organiser is
  judged afresh. Accepting a taken date is red and asks again.
- The calendar entry and the confirmation email go together: under a
  confirming draft, "Confirm event and send" sends it and then enters every
  date. "Send without confirming yet" sends the text only. Each entry has
  the title, and as its description what happens and "Organiser:" with the
  group (if named) and the name and email address of the person who wrote.
  With Google Calendar, a link opens it from the calendar check and from the
  sign "All dates are in Google Calendar".
- The middle column scrolls down a little when something new comes in (a
  draft, review buttons, a message), leaving the end of the previous email
  visible.
- The right column is short and easy to scan: "Staff to decide" names only
  the problems, in a few words; the notes of the values, room and past-email
  checks are keywords; the past emails list similar conversations only after
  "Expand"; "Steps so far" is folded away until clicked.
- Every review button has a (?) that explains what it does.
- Dates of requests still in planning are held as tentative (orange in the
  calendar preview) as soon as the organiser names them, unless they were
  found taken. Other requests on the same slot are flagged "staff to decide";
  the other request is never named to the organiser.
  Equipment the organiser asks for is judged item by item, also when it is
  added later: an item the Kulturraum does not have (a freezer) is red in the
  event details, listed under "Staff to decide" and turns the room check
  orange, and the draft asks whether the event works without it; staff can
  accept it. An unclear item (two projectors when one is listed) is orange
  and for staff to clarify.
  Equipment on request, house rules (insurance, cleaning, keys) and
  practical questions the documents cannot answer never hold up a
  confirmation: the reply says that staff confirm or clarify them.
- For now every reply is written in English, whatever the language of the
  email. German replies come later.
- A diagram of the agent's nodes and tools stays visible and highlights the
  step that is currently running, so it is clear when the agent checks the
  calendar, the infrastructure or the values. It can be enlarged.
  It is drawn compactly, in four numbered boxes from left to right, aligned
  at the top: 1 Read, 2 Checks for event planning, 3 Draft answer for event
  planning, 4 Human review. The four checks run in parallel and sit in a
  tight 2x2 block; the three drafts (only one is written) are three tight
  rows. Boxes 2 and 3 are lower than boxes 1 and 4, and "Generic question"
  sits centred below box 2, as the counterpart of the checks. In the review box the main flow is a column read from
  top to bottom (human review, read your feedback, send reply); the rework
  loop (rewrite draft, confirm new facts) is on its left, "add to calendar"
  on its right, with the end below it (bottom right of the drawing). Ignored emails end at their own end dot next to
  "Sort email", not with an arrow across the drawing. It shows every
  real route of the graph, with short, straight arrows. Three buttons in
  its title, in the same look: "Hide" (only the title), "Small" (a low strip,
  the default) and "Enlarge" (across the page, closed with "✕ Close").
- The diagram shows the state of every step for the selected email:
  running (amber), done (a clear green, darker than the boxes), waiting for
  the volunteer (red, so a pending review is obvious), and not needed for
  this email (grey). Steps are greyed once the email is sorted: the event
  checks and drafts for a general question, "answer question" for an event
  request, and later the two drafts that were not chosen. The finished
  draft shows its result after its label: a green tick (confirmation), an
  amber question mark (questions) or a red cross (decline).
- With the mouse over a step, a small box says at once what the step does,
  its state (done, running, waiting for you, not applicable, not reached
  yet) and, when done, its result (e.g. "ok (2 similar)").
- The calendar check has a button that opens a small calendar preview with
  the booked days, the days held for requests in planning (orange) and the
  requested dates.
- The calendar and the temporary information can be edited by the volunteer:
  an "Edit" button, then "Save" and "Cancel". The temporary information has
  an "Expand" button while editing: the same fields in a large window in the
  middle of the screen ("Smaller view", Escape or a click beside it go back;
  what was typed is kept).
- The results of the checks are shown in short form; "Expand" shows the
  whole text.
- In the change request field of a draft, the Enter key asks for the rewrite.
- "Start over" next to the "Emails" title forgets the work on all emails at
  once (after a confirmation), as "Start over" does for a single case.
- An "Admin" button (gear icon) in the header, which becomes "Back to the
  emails" (envelope icon) on the admin page, opens an admin page with the whole graph
  (every step and every connection, coloured for the selected case) and the
  settings: the models, limits (attempts per step, step limit of an agent,
  days per calendar lookup, length of the messages used for matching), the
  confidence threshold and every prompt. Changes are saved with "Save" and
  apply to the next step; each changed setting can be reset to its default.
- The admin page also shows, read-only, a folded "Status" box (is the
  OpenRouter key set, which models are in use, where the data is kept and how
  much is in it). Clicking a step in the diagram shows what that step is (a
  model call, an agent, plain code or a pause), which documents go into its
  prompt, which tools it may call, and lists only its prompts and settings.
  A value outside its range, or an unknown placeholder in a prompt, is
  refused with an explanation.
- The admin page shows what the models cost today: the total against a daily
  limit (default 1 US dollar for the whole app), and a table by step and
  model with calls, tokens and cost, including the search over past emails.
  At the limit the assistant stops until the next day or until the limit is
  raised. The same numbers (without a limit) are shown for the last 7 days
  and in total ("since" the first day with a recorded call). The main page shows nothing about cost.
- The admin page has a "Documents" part next to "Settings": the Kulturraum
  documents with their size and last change, each with an "Edit" button.
  Editing is guarded twice: a warning before the text opens, and another
  before it is saved. The old text is kept, so a wrong change can be undone.
  Below, a read-only summary of the search index of past emails (chunks,
  conversations, embedding model, when it was built). The index cannot be
  edited on the admin page.
- A "Help" button (book icon) in the header, on both pages, opens the help
  in a new tab: two short intro films (animated, captions only), four
  one-page overviews that can be printed (a comic strip, the screen with
  numbered marks, a cheat sheet, and one page for other organisations) and
  the user guide, a web page with real screenshots of three examples (a
  repair café from the first email to the calendar, a quick question, an
  email to ignore) and a reference. The help is in English, uses no
  technical terms, shows invented emails only and can be read without
  signing in. (Built.)
- A "Report" button in the header, on both pages, opens a small
  window where the volunteer may say what went wrong. It saves a snapshot of
  the selected case and of the app (settings changed, temporary information,
  today's costs, the error on screen) as a file, for the developers to look at
  later. Nothing is sent by email.
- Next to it, a "Suggestion" button (lightbulb icon) works the same
  way, but the volunteer must write a comment. Suggestions are saved apart
  from problem reports (`backend/data/reports/suggestions`).
- On the admin page the models are chosen from lists. Only small, cheap
  "everyday" models from different providers are offered (OpenAI, Anthropic,
  Google, DeepSeek): the assistant answers routine requests from fixed
  documents, and what is too complex for these models goes to a human, not to
  a bigger model. Every model in the list works with the current OpenRouter key.
- On the admin page every limit shows its
  allowed range, the groups of settings can be folded, explanations appear
  when hovering over the (?) of a setting, and the settings panel can be
  made wider by dragging.
- The pages use the Kulturraum's logo and greens. The emails column takes
  about a fifth of the width and can be made wider by dragging; the emails
  are compact rows without frames, separated by a thin green line, and
  the statuses that need a volunteer stand out: "waiting for review" in red,
  "new" in orange.

## Future work (not part of the first delivery)

### Communications (newsletter, newspaper)

The GUI shows a small preview of the existing events in form of a simplified calender. As per user request, two event-related communications can be generated:

Newsletter: the user can provide feedback about how recent events went, incl. pictures, attendance, or remarkable facts. With that, a short newsletter can be drafted, sharing those highlights from the last N days, and then sharing the calendar with the upcoming activities in the next N days.

Newspaper: an email to the local newspaper can be drafted, with a list of upcoming events, briefly described. The newspaper will add them to the "agenda" section.
