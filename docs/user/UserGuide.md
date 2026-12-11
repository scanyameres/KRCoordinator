# User guide

How to use the Kulturraum coordination assistant day to day, with worked
examples. What it does in short: [Overview.md](Overview.md). How to install and
start it: [README.md](../../README.md). How it is built: [Architecture.md](../Architecture.md).

The examples use the invented emails that come with the app, so you can try
everything without a real mailbox. Sending is simulated: a "sent" reply is
only stored.

## The screen

| Where | What you see |
|---|---|
| Left | **Emails**: new ones in orange, "waiting for review" in red, unread in bold. Above the list: a search field and a filter (e.g. **To do** shows only what needs you). Below: **Temporary information** (facts valid for a while, e.g. "closed in January"). |
| Centre, top | **What the assistant is doing**: the diagram of its steps. Amber = running, green = done, red = waiting for you, grey = not needed for this email. Hover over a step to see what it does and its result. |
| Centre, bottom | **Conversation** and the **Draft reply**. |
| Right | **About the case**: kind of request, event details (green confirmed, orange in discussion, red missing), the four checks, and the steps so far. Can be hidden. |
| Header | **EN / DE** language, **Report a problem**, **Admin**. |

## Everyday workflow

1. Click an email on the left. It is marked as read.
2. Press **Let the assistant work on it**. Watch the diagram; it takes about
   half a minute.
3. Read the right column: the kind of request, the details and the checks.
   **Expand** shows a check's full text; **Show calendar** at the calendar
   check opens a small calendar with the requested date.
4. Review the draft in the centre and choose:
   - **Send**: the reply is sent as it is (or **Send my version** after you
     edited the text);
   - **Ask for a rewrite**: type what should change and press Enter;
   - **Reject, I handle it myself**: the case is marked as handled manually.
5. When the organiser answers, select their email and start the assistant
   again (or type the answer into **The organiser's answer** under the case).

## Examples

### 1. An event request, from first email to confirmation

*Email "Anfrage: Lesung mit Gespräch im Kulturraum" (Maren Oltmann, a reading
in January, 19–21 h, 20–30 guests, asks about a microphone and chairs).*

- The assistant sorts it as an **event request** and sends a **first short
  reply** (shown with a green "Sent").
- The checks run: values ok (public, free), calendar lists free weekday
  evenings in January, infrastructure answers the microphone and chairs
  question.
- Event details: the date is **red** (only "a weekday in January"), the times
  are **orange** or green depending on how firm they are.
- The draft thanks her, answers the equipment question and asks for a
  concrete date. Press **Send**.
- Her answer arrives as "Mein Leseabend – Terminvorschlag" (Wednesday
  20 January, 19–21 h). The assistant suggests that it **belongs to the open
  case**; press **Add to this case**. Now the date is green, the draft
  **confirms** the event and announces the usage agreement and the event
  form. After **Send**, the event appears in the calendar.

### 2. A request that does not fit

*Email "Raum für Geburtstagsfeier am 13. Februar?" (a private 40th birthday,
invited guests only).*

The values check reports a **problem**: events at the Kulturraum must be open
to everyone. The draft politely declines and explains why. Read it, adjust the
tone if you like, and send.

### 3. A question that is not about an event

*Email "Spendenquittung" (a donation receipt for the tax return).*

The assistant sorts it as **money / donations** and skips the event checks
(they turn grey in the diagram). It reads the Kulturraum documents and drafts
an answer. If a person must decide or look something up, the draft is marked
**uncertain** and the notes say "a person should decide".

### 4. Telling the assistant something new

While reviewing any draft, type for example: *"Mention that this week we only
have 10 chairs"* and press Enter.

- Before rewriting, the assistant shows **Your input contains information
  about the Kulturraum**, with the fact it found.
- Choose **Keep** (and set **Valid until**, e.g. Sunday), **Edit** or
  **Cancel**, then **Continue**.
- Kept facts appear under **Temporary information** on the left and are used
  in every case until the end date. If your input contradicts the documents,
  you are shown the document's text and can go **back to the draft**.

The same field changes the calendar: *"delete the Sprachcafé on 21 January"*.
Requests unrelated to the email or the Kulturraum are refused.

### 5. A follow-up written as a new email, from a new address

*Email "Our dates" from "Repair-Team Lindau": Tobias, who proposed a repair
café earlier from his personal address.*

The assistant suggests the earlier repair café conversation although the
sender and subject differ; confirm it. By contrast, Maren's "Noch eine Idee:
Lesung für Kinder" is a second, separate event: it is offered as a **new
case**, and you can still pick a conversation yourself if you disagree.

## Corrections and housekeeping

- **Temporary information**: **Edit** to change or remove facts, then **Save**.
- **Calendar**: open it from the calendar check, **Edit**, **Save**.
- **Start over** next to a case's subject forgets the work on that email;
  next to "Emails" it forgets the work on all of them (after a confirmation).
- **Report a problem** saves a snapshot of the case for the developers;
  write a sentence about what went wrong.

## Admin page (for the person who maintains the app)

- **Settings**: which models are used, limits, the confidence threshold and
  every prompt. Each setting shows its allowed range and can be reset.
- **Costs**: today, last 7 days and total, by step and model. At the daily
  limit (default 1 US dollar) the assistant pauses until the next day.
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
| The draft is marked "uncertain" | Read it carefully: the assistant was not sure, or two documents disagree (a "Sources disagree" warning tells you which). |
| "Past emails" says "not needed" | No past conversation was similar enough; nothing to do. |
