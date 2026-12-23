# User guide

How to use the Kulturraum coordination assistant day to day, with worked
examples. What it does in short: [Overview.md](Overview.md). How to install and
start it: [README.md](../../README.md). How it is built: [Architecture.md](../Architecture.md).

The examples use the twelve invented emails that come with the app and the
Kulturraum calendar from December 2026 to February 2027, so you can try
everything without a real mailbox. Sending is simulated: a "sent" reply is
only stored. What the examples describe was seen in test runs on 12 December
2026. The assistant writes every draft anew, so your wording will differ, and
now and then a check may judge differently.

## Signing in

Before you sign in, only the diagram of the assistant's steps and the sign-in
form can be read; everything else is blurred. Enter your user name and password
and press **Sign in**. You stay signed in on this computer for a week, or until
you press **Sign out** at the top right. Forgot your password? Whoever looks
after the app can set a new one.

## The screen

| Where | What you see |
|---|---|
| Left | **Emails**: new ones in orange, "waiting for review" in red, unread in bold. An orange **Staff to decide** marker means a point needs a staff decision (filter: **Staff to decide**). Above the list: a search field and a filter (e.g. **To do** shows only what needs you; the number before each option says how many emails it shows). "Unread" and "To do" are different: an email the assistant ignored can be unread but already done, and an opened email can still wait for your review. Below: **Temporary information** (facts valid for a while, e.g. "closed in January"). |
| Centre, top | **What the assistant is doing**: the diagram of its steps. Amber = running, green = done, red = waiting for you, grey = not needed for this email. Hover over a step to see what it does and its result. "Hide", "Small" and "Enlarge" change its size. |
| Centre, bottom | **Conversation** and the **Draft reply**. |
| Right | **About the case**: kind of request, **Staff to decide** (orange box, if any), event details (green confirmed, orange in discussion, red missing or "doesn't work"), for an event with several dates the list of **Dates of this event** (a taken one in red), the four checks (with Google Calendar, "Open Google Calendar ↗" next to the calendar check), and the steps so far (click to unfold). Can be hidden. |
| Header | **EN / DE** language, **Report a problem**, **Share a suggestion**, **Admin**, your name and **Sign out**. |

## Everyday workflow

1. Click an email on the left. It is marked as read.
2. The assistant first checks whether the email continues a conversation that
   is already open. Then:
   - a new conversation: press **Let the assistant work on it**;
   - "This looks like a follow-up to an open case": press **Add to this
     case**, or **Start as a new case** if the suggestion is wrong.
3. Watch the diagram; a run takes about half a minute. If the answer will take
   the team some days, a **First short reply** is sent at once (marked "Sent").
4. Read the right column: the kind of request, the details and the checks.
   **Expand** shows a check's full text; **Show calendar** at the calendar
   check opens a small calendar with the requested date.
5. Review the draft in the centre and choose:
   - **Send**: the reply is sent as it is (or **Send my version** after you
     edited the text);
   - **Ask for a rewrite**: type what should change and press Enter;
   - **Reject, I handle it myself**: the case is marked as handled manually.
6. When the organiser answers, their email appears on the left: select it and
   add it to the case (step 2). For a quick test you can also type an answer
   into the box **SIMULATION FOR DEMO PURPOSES: Write the organiser's answer**
   under the case.

## Examples

### 1. A reading: from the first email to the calendar

*"Request: reading and talk at the Kulturraum" (Maren Oltmann: a weekday
evening in January, 19–21 h, 20–30 guests, asks about a microphone and
chairs).*

- Sorted as an **event request**; a first short reply is sent.
- Checks: **Rules and values** ok (public, free). **Calendar**: information
  missing, because she gave no day; it lists the free weekday evenings in
  January (13, 20 and 27 January are taken). **Infrastructure**: ok, but its
  notes start with "Staff to decide": up to 30 guests is more than the 25
  seated the room takes without asking staff. That is your decision, not a
  question for Maren, so the draft is marked **uncertain**.
- Event details: the date and times are **missing**. The number of guests is
  optional and never holds anything up.
- The draft answers the chair and microphone questions, lists the free
  evenings, and asks for a day. **Send**.

Then open **"My reading evening – proposed date"**. The assistant recognises
it as her follow-up (about 99 % sure): **Add to this case**. She asks for
**Wednesday 20 January, 19–21 h**, but the StrickTreff is in the calendar then.
The calendar check reports a **problem**, the date turns red ("doesn't work"),
and the draft proposes 18, 19, 21 or 22 January instead. **Send**.

To play her answer, type into the SIMULATION box: *"Ok then on the 21st"* and
press **Add the answer and run again**. The time she gave earlier still holds. Now every detail is settled and all checks are ok:
the draft **confirms** the evening and announces the usage agreement and the
event form. After **Send**, the event is in the calendar on 21 January and
the case shows **event confirmed**. If you confirmed an event yourself
("all fine, confirm it") although a check still had doubts, it shows
**confirmed by staff** instead. The label stays when the organiser writes again.

### 2. A follow-up from a different address, and an overlap

*"Repair café proposal" (Tobias: a monthly repair café on a Saturday around
midday, asks which Saturdays are free).*

The draft lists the free Saturdays in January and February and asks for a
date and times. **Send**.

**"Our dates"** comes from "Repair-Team Lindau", a new address with a
different subject. The assistant still suggests the repair café conversation:
**Add to this case**. Tobias wants Saturday 30 January, 12–16 h, then every
last Saturday. The calendar check finds the **overlap**: the "Offenes
Wohnzimmer" runs until 13:00 on 30 January and on 27 February. The draft
offers 23 January and 20 February instead. **Send**.

Answer as Tobias in the SIMULATION box, e.g. *"Fine, then let's start on
Saturday 23 January, 12:00 to 16:00."* The draft confirms the first date, and
after **Send** it is in the calendar.

### 3. A second idea is a new case

*"Another idea: a reading for children" (Maren again, a story hour on a
Saturday morning in April).*

Although the sender is the same, the assistant says it is a **separate
event**: there is no suggestion, only **Let the assistant work on it**. (If
you disagree, **It belongs to an existing conversation** lets you choose
one.) The draft names the free Saturdays in April and asks for a date and
times.

### 4. A complete request, and moving it later

*"Room request: seed swap evening on 18 February" (Lena Vogt: title, date,
times, about 15 people, chairs and tea corner).*

Everything is there and all checks are **ok** ("18 February" means the next
18 February; no year is needed). The draft **confirms** the event straight
away. After **Send** it is in the calendar and the case shows **event
confirmed**.

Then **"Seed swap evening: can we move it?"**: Lena asks for Wednesday
24 February. She wrote it with "Reply", so the assistant knows for sure that
it belongs to her case. Add it to her case. The assistant reads the new date
and checks it like a new request. On the right, the details show the date she
wants, and a note says that the booking on 18 February stays for now. The
StrickTreff is in the calendar on 24 February, so the date is red and the draft
offers other free dates. **Send** it.

Lena answers *"Then on the 25th at the same time?"*. That day is free, so the
draft **confirms the change**. Above the buttons you see what will happen in
the calendar: *Change: 2027-02-18 → 2027-02-25*. Press **Move event and
send**: the reply goes out, the calendar entry moves (the same entry, not a
second one), and the event details show the new date. To answer without moving
the event yet, press **Send without confirming yet**.

The same happens when the organiser wants more people or other equipment: the
right column shows the new value and the one confirmed before, and the button
is **Confirm change and send**. A thank-you or a question is simply answered.

If they ask for something the Kulturraum does not have (*"and a freezer?"*),
**Equipment** turns red with "Not available: freezer", it is listed under
**Staff to decide**, the room check in the diagram turns orange, and the draft
asks whether the event works without it. If staff can get one, accept it with
**Edit details**; accepting covers everything listed under Equipment.

If the organiser **cancels**, the draft confirms the cancellation. **Cancel
event and send** sends it and deletes the event from the calendar; the case
then shows **event cancelled**. If they write again because they want the
event after all, it is planned like a new request.

You can also start a calendar change yourself, in the rewrite field (see
example 9): the assistant shows each change first, and you **Approve** it. At
most a few per request (a limit on the admin page).

### 5. A request that does not fit

*"Room for a birthday party on 13 February?" (a private 40th birthday,
invited guests only).*

Whatever the calendar says, **Rules and values** reports a **problem**: events
at the Kulturraum must be open to everyone. The draft politely declines and
invites him to come back with a public event. Adjust the tone if you like,
and send.

### 6. Questions that are not about an event

The event checks are skipped (grey in the diagram); the assistant reads the
Kulturraum documents and drafts an answer.

- **"Wheelchair access"** (Karl Huber): answered from the documents with
  confidence: step-free access, an accessible toilet in the nearby Cavazzen
  building.
- **"Donation receipt"** (Helga Brandl) and **"Can I help out?"** (Priya, who
  wants to volunteer): the documents do not settle these, so the drafts are
  marked **uncertain**, "a person should decide". Check the facts, edit the
  draft or handle it yourself.

For now every draft is written in English, also for an email in German.

### 7. An email that asks for nothing

*"Your order #48213 has shipped" (an automatic shipping notice for chairs the
Kulturraum ordered).*

Sorted as **not relevant** and marked **ignored**: no reply, no draft, the
reason is shown. Deal with it outside the tool if needed.

### 8. Telling the assistant something new

While reviewing any draft, type for example *"Mention that this week we only
have 10 chairs"* and press Enter.

- Before rewriting, the assistant shows **Your input contains information
  about the Kulturraum**, with the fact it found.
- Choose **Keep** (and set **Valid until**, e.g. Sunday), **Edit** or
  **Only for this case**, then **Continue**. "Only for this case" stores
  nothing, but the fact still holds for this case; a yellow note next to the
  draft reminds you before sending.
- Kept facts appear under **Temporary information** on the left and are used
  in every case until the end date. If your input contradicts the documents,
  you are shown the document's text and can go back to the draft (**My input
  was wrong, back to the draft**).

Requests unrelated to the email or the Kulturraum are refused.

### 9. Asking for a calendar change

While reviewing a draft, ask for a rewrite that changes the calendar, for
example *"The Sprachcafé on the 21st is cancelled, delete it and tell the
organiser"*.

- The assistant changes nothing on its own. It shows **The assistant wants to
  change the calendar**, with each change it would make (**Add**, **Change**
  or **Delete**, with date, time and title).
- Choose **Approve** or **Reject** for each change. When rejecting you can
  say why; the assistant reads it. Then **Continue**.
- Only approved changes are made, and the assistant finishes the draft. The
  steps list shows which changes were made and which you rejected.

## When does the assistant confirm?

It writes a confirmation when every mandatory detail is settled (title,
description, organiser and contact, date, start and end time) and the checks
of rules and values, calendar and room are all **ok**. After **Send** the
event goes into the calendar by itself, and the planning is over: later emails
in this conversation are answered without checking or confirming again.

What does **not** hold up a confirmation: an unknown number of guests, up to
40 people standing or 25 seated, equipment on request (staff confirm it before
the event), house rules such as insurance or keys (the usage agreement covers
them), and questions the documents cannot answer in detail. A date without a
year means the next such day, and the sender's email address counts as the
organiser's contact.

What does: a missing or unclear date or time, a taken slot, or something that
breaks the rules. More than 40 standing or 25 seated does not go back to the
organiser: the check says "Staff to decide" and the draft is marked
**uncertain**, so you decide.

**Your word counts.** Whatever you tell the assistant about the case, in a
rewrite request or in your own version of the reply, is kept as a staff note
and prevails over the documents. If it changes the case (*"35 people is
fine"*, *"the overlap is fine, confirm the event"*, *"she agreed on the phone
to 21 January"*), the checks run again with it (they blink in the diagram) and
the decision follows. A green note says so; your text is kept. Wording-only
requests (*"shorter"*) just rewrite the text.

Under the draft you always see what sending does: *"When you send this reply,
the event goes into the calendar: …"*, or that it will not, because the
decision is not "confirm".

## Events with several dates

An event can have several dates: one event in a few parts (*"Saturday 13
February 18–21 h and Sunday 14 February 10–13 h"*) or a regular series
(*"the second Wednesday of every month, February to April"*). The right column
lists **Dates of this event**. Every date must be free before the assistant
confirms; a taken one is red, and the draft offers alternatives. After **Send**
each date becomes its own calendar entry. To cancel or move one date later,
ask for it in a rewrite (*"delete the language exchange on 14 April"*) or edit
the calendar by hand; the other dates stay.

Nothing is open-ended: for *"every first Thursday"* without an end, the
assistant asks until when.

## Staff to decide

The assistant talks to the organiser on its own, but staff approve every
event in the end. An orange **Staff to decide** box in the right column (and
a marker in the email list) lists what needs a staff decision before you
send a confirmation:

- a regular series (staff approve the whole series);
- dates more than 6 months ahead (not refused, but checked by staff);
- more than 40 people standing or 25 seated, or more dates than the event
  request form allows (at most 6 per series);
- a date already **held** for another request that is still being planned;
- facts you gave that are used only for this case;
- a check that is not sure, or a later email that disagrees with a detail
  you set;
- an organiser who has already been asked back twice: are the open points
  really open?

To approve, say so in a rewrite request (e.g. *"the series until September
is approved"*), or use **Edit details** in the right column (while a draft
waits for you). It is the one place to settle things yourself:

- **Type in** what was agreed outside the emails, e.g. on the phone. These
  values are marked *set by staff* and always hold; every detail still *in
  discussion* counts as settled as shown. Empty a field to go back to what
  the emails say.
- **Tick** the points that are fine (a point under *Staff to decide*, a
  check, or a detail *in discussion* / *doesn't work*), e.g. 30 guests
  instead of 25. They no longer hold anything up.

Then **Save details**: you get a new draft, nothing is sent. If the organiser
writes again, everything is checked afresh.

A **taken date** is different: its tick box is red and saving asks again,
because the room could be double-booked. Only continue if the other booking
is cancelled or the times really don't overlap.

When the draft confirms the event, there are two ways to send it:

- **Confirm event and send**: the email goes out, then every date goes into
  the calendar. A green sign on the right shows when all dates are in.
- **Send without confirming yet**: the email goes out, nothing goes into the
  calendar (e.g. a last question; change the text so it doesn't promise the
  booking).

Not sure what a button does? Point at the small **(?)** next to it.

**Tentative dates.** As soon as an organiser names a date, it is held for
them while the request is planned: orange in the calendar preview. A second
request for the same slot is not refused but marked "Staff to decide"; the
other organiser is never named. The hold goes away when the request is
confirmed (then it is a real entry), declined, handled by hand or started
over. Dates we only offered hold nothing.

## Corrections and housekeeping

- **Temporary information**: **Edit** to add, change or remove facts, then **Save**.
- **Calendar**: open it from the calendar check, **Edit**, **Save**.
- **Start over** next to a case's subject forgets the work on that email;
  next to "Emails" it forgets the work on all of them (after a confirmation),
  including the replies sent and the calendar entries made for them.
- **Report a problem** saves a snapshot of the case for the developers;
  write a sentence about what went wrong.
- **Share a suggestion** works the same way for ideas: write what could be
  better (a comment is required), then **Send**.

## Admin page (for the person who maintains the app)

- **Settings**: which models are used, limits, the confidence threshold and
  every prompt. Each setting shows its allowed range and can be reset.
- **Costs**: today, last 7 days and total, by step and model. At the daily
  limit (default 1 US dollar) the assistant pauses until the next day. Running
  all twelve examples costs a few cents.
- **Documents**: the Kulturraum documents the assistant reads. Editing asks
  twice; the old text is kept. Lasting facts belong here, temporary ones in
  the temporary information.
- **The whole graph**: click a step to see its prompts, documents and tools.

## When something goes wrong

| You see | What to do |
|---|---|
| "Cannot reach the API" | The backend is not running: start it with `start.bat`. |
| "The run stopped with an error" | Press **Try again**. If it repeats, **Report a problem**. |
| "The daily cost limit is reached" | Wait until tomorrow, or raise the limit on the admin page. |
| The draft is marked "uncertain" | Read it carefully: the assistant was not sure, a person should decide, or two sources disagree (a "Sources disagree" warning tells you which). |
| "Past emails" says "not needed" | No past conversation was similar enough; nothing to do. |
