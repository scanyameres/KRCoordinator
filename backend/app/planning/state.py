"""State of one case, and the shapes of the data the models fill in.

A "case" is one email conversation with one organiser. Its state travels
through the graph: every node reads it and returns only the keys it changes.
The checkpointer saves it after every step under the case's thread_id, so a
case can be paused for review and continued days later.
"""

import operator
import re
from datetime import date
from typing import Annotated, Literal

from langgraph.graph.message import add_messages
from pydantic import BaseModel, Field
from typing_extensions import TypedDict

from app.settings import MANDATORY_DETAILS


class CheckResult(BaseModel):
    """What one check found. The field descriptions are sent to the model.

    Pydantic is used here because this data comes from a model and must be
    validated. Inside the state it is stored as a plain dict (`model_dump()`).
    """

    status: Literal["ok", "missing_info", "problem"] = Field(
        description=(
            "'ok' if nothing stands in the way. 'missing_info' if the organiser "
            "has to tell us more before this can be judged. 'problem' if "
            "something does not fit."
        )
    )
    notes: str = Field(
        description=(
            "Notes in English for the volunteer: what you found, answers to the "
            "organiser's questions, and what is missing. Two to four sentences, "
            "or keywords if your task asks for them."
        )
    )
    confidence: float = Field(
        ge=0.0,
        le=1.0,
        description="How sure you are, from 0.0 to 1.0. Use a low value if the email is vague.",
    )
    conflicts: list[str] = Field(
        default_factory=list,
        description=(
            "Places where two sources of Kulturraum information disagree on "
            "something that matters for this case. One item per disagreement, "
            "in English, naming both documents and what each says, e.g. "
            "'room_and_equipment says 22 chairs; learned_information says only "
            "10 chairs this week.' Empty if the sources agree."
        ),
    )
    rejected_details: list[str] = Field(
        default_factory=list,
        description=(
            "Names of event details (e.g. 'date', 'start_time', 'end_time', "
            "'expected_people', 'equipment') whose value the organiser proposed "
            "but which does not work according to your check, e.g. 'date' if "
            "that day is taken. Empty if nothing proposed is ruled out."
        ),
    )


class EquipmentItem(BaseModel):
    """One thing the organiser asked for, and whether the Kulturraum has it."""

    item: str = Field(description="The item in English, with the number if one was named, e.g. 'two projectors'.")
    availability: Literal["available", "on_request", "unclear", "not_available"] = Field(
        description=(
            "'available': listed as always available, in the number asked for, or "
            "staff said in a staff note that it is fine. 'on_request': listed as "
            "on request. 'unclear': listed, but more or something other than "
            "listed is asked for (e.g. two projectors when one is listed). "
            "'not_available': the Kulturraum information does not list it."
        )
    )


class InfrastructureCheck(CheckResult):
    """What the room check found: a CheckResult, plus a verdict per item."""

    equipment_items: list[EquipmentItem] = Field(
        default_factory=list,
        description=(
            "Every piece of furniture or technology the organiser wants from the "
            "Kulturraum, one entry each. Not what they bring themselves."
        ),
    )


class PastCase(BaseModel):
    """One earlier conversation that resembles the current request."""

    thread_id: str = Field(description="The id of the past conversation, as given by the search.")
    why: str = Field(description="A few keywords in English: how it is similar, and how it went.")


class PastReply(BaseModel):
    """Points at one earlier Kulturraum reply. The code fetches its exact text."""

    thread_id: str = Field(description="The id of the past conversation.")
    position: int = Field(description="The number n of the Kulturraum's email in that conversation.")
    why: str = Field(description="One short sentence in English: which questions it answers that the new reply also needs to answer.")


class PastEmailsCheck(CheckResult):
    """What the check of the past emails found: a CheckResult with two extras."""

    similar: list[PastCase] = Field(
        default_factory=list,
        description="At most three earlier conversations about a similar event or request, best first. Empty if none.",
    )
    reply_to_reuse: PastReply | None = Field(
        None,
        description=(
            "An earlier reply of the Kulturraum (an email from='kulturraum') that "
            "the new reply can build on, or empty if none fits well."
        ),
    )


class Session(BaseModel):
    """One date of an event that has several (see `EventDetails.further_sessions`)."""

    date: str = Field(description="YYYY-MM-DD. Without a year, the next such day after today.")
    start_time: str = Field(description="Start time as HH:MM (24 hours).")
    end_time: str = Field(description="End time as HH:MM (24 hours).")


class EventDetails(BaseModel):
    """The facts about the proposed event, collected from the conversation.

    Every field starts empty (None) and is only filled with what the organiser
    actually wrote. Two exceptions follow the Kulturraum's rule that an event
    is open to everyone and free unless the organiser says otherwise:
    `open_to_everyone` and `free_entry` start as True. The field descriptions
    are sent to the model.
    """

    title: str | None = Field(None, description="Short name or type of the event, at most six words, e.g. 'Reading with discussion'.")
    description: str | None = Field(None, description="What happens at the event, in English, at most twelve words.")
    organiser_name: str | None = Field(None, description="Name of the person or group organising, nothing else.")
    organiser_contact: str | None = Field(None, description="Email address or phone number of the organiser, nothing else.")
    date: str | None = Field(
        None,
        description=(
            "The one specific date the organiser asked for or agreed to, as "
            "YYYY-MM-DD; for an event with several dates, the first one. Without "
            "a year, the next such day after today. Leave empty if only a rough "
            "period or several options to choose from were named."
        ),
    )
    start_time: str | None = Field(None, description="Start time as HH:MM (24 hours).")
    end_time: str | None = Field(None, description="End time as HH:MM (24 hours).")
    expected_people: str | None = Field(None, description="Expected number of people, e.g. '30' or '20 to 30'.")
    open_to_everyone: bool = Field(
        True,
        description=(
            "False only if the emails say the event is for invited guests only. "
            "Otherwise True: events are open to everyone unless said otherwise. "
            "Signing up in advance still counts as open."
        ),
    )
    free_entry: bool = Field(
        True,
        description=(
            "False only if the emails say participants must pay or are expected "
            "to give a set donation. Otherwise True: events are free unless said "
            "otherwise. A voluntary donation box still counts as free."
        ),
    )
    equipment: str | None = Field(None, description="Furniture and technology the organiser asked for, as a short list of keywords in English.")
    recurrence: str | None = Field(
        None,
        description=(
            "How often, in a few words: 'once', 'two parts' or the rhythm of a "
            "regular event, e.g. 'monthly, last Saturday, until June'."
        ),
    )
    regular: bool = Field(
        False,
        description=(
            "True for a regular event that repeats in a rhythm (weekly, "
            "monthly, 'every second Wednesday'). False for a one-off event, "
            "also one held in a few parts (e.g. two consecutive Saturdays, or "
            "Saturday evening and Sunday morning)."
        ),
    )
    further_sessions: list[Session] = Field(
        default_factory=list,
        description=(
            "Every date of the same event after the first one (which goes into "
            "date, start_time and end_time), in order. For a regular event, list "
            "every date up to the end the organiser named. Empty for a one-off event."
        ),
    )
    series_open_ended: bool = Field(
        False,
        description=(
            "True only for a regular event ('every Wednesday', 'monthly') for "
            "which the organiser named no end date or number of dates."
        ),
    )
    in_discussion: list[str] = Field(
        default_factory=list,
        description=(
            "Names of the fields above that have a value which is not settled "
            "yet: the organiser was unsure or vague about it ('probably', "
            "'around', 'maybe'), offered alternatives, asked whether it is "
            "possible, or the emails are still negotiating it. A clearly "
            "stated value is settled. Never list an empty field. That the "
            "Kulturraum asked for a detail does not put it in discussion. If "
            "unsure whether the organiser gave a value at all, leave the field "
            "empty instead."
        ),
    )


# The details that must be known before an event can be confirmed are listed
# in `app/settings.py` (MANDATORY_DETAILS). They must be fields of EventDetails:
# a typo fails at start-up.
assert all(name in EventDetails.model_fields for name in MANDATORY_DETAILS), "MANDATORY_DETAILS: unknown field"


# The fields of EventDetails that describe the event (all but the bookkeeping list).
# The dates are not in this list: they are shown together as sessions
# (`all_sessions`), not as single fields.
NOT_DETAILS = ("in_discussion", "further_sessions", "series_open_ended", "regular")
DETAIL_NAMES = [name for name in EventDetails.model_fields if name not in NOT_DETAILS]


def all_sessions(event: dict | None) -> list[dict]:
    """Every date of the event as {"date", "start", "end"}: the first one (the
    date and time details, possibly incomplete) and the further sessions."""
    event = event or {}
    first = {"date": event.get("date"), "start": event.get("start_time"), "end": event.get("end_time")}
    further = [
        {"date": s["date"], "start": s["start_time"], "end": s["end_time"]}
        for s in event.get("further_sessions") or []
    ]
    return [first, *further] if any(first.values()) or further else []


def with_calendar_dates(event: dict, entries: list[dict]) -> dict:
    """The event details with the dates and times of its calendar entries.

    For a confirmed event the calendar says when it takes place, also after a
    volunteer moved an entry (by hand or with a change request).
    """
    if not entries:
        return event
    first, *further = entries
    return {
        **event,
        "date": first["date"],
        "start_time": first["start"],
        "end_time": first["end"],
        "further_sessions": [
            {"date": e["date"], "start_time": e["start"], "end_time": e["end"]} for e in further
        ],
    }


def missing_details(event: dict | None) -> list[str]:
    """Return the names of the mandatory details that are still empty."""
    event = event or {}
    return [name for name in MANDATORY_DETAILS if event.get(name) is None]


def detail_status(event: dict | None, name: str, rejected: list[str] = ()) -> str:
    """Where one detail stands. The interface colours the detail accordingly.

    confirmed       it has a clear value                       (green)
    in_discussion   mandatory, with a value not settled yet    (orange)
    rejected        it has a value, but a check ruled it out   (red)
    missing         mandatory and empty                        (red)
    optional        not mandatory and empty                    (grey)

    An optional detail (e.g. expected_people) is never "in discussion": a
    vague value like "20 to 30" is nice to know and holds nothing up, so it
    is shown like any other given value.

    `rejected` lists the details the checks ruled out (`rejected_details` in
    `planning/nodes.py`): a proposed date that is taken is no agreed date.
    """
    event = event or {}
    if event.get(name) is not None and name in rejected:
        return "rejected"
    if event.get(name) is None:
        return "missing" if name in MANDATORY_DETAILS else "optional"
    # .get: cases saved before this field existed have no "in_discussion" key.
    unsettled = name in MANDATORY_DETAILS and name in event.get("in_discussion", [])
    return "in_discussion" if unsettled else "confirmed"


def next_occurrence(day: str | None, today: date) -> str | None:
    """The date moved into the future: "2026-01-20" in December 2026 -> "2027-01-20".

    An event request is always for a day still to come. Organisers often
    write "20 January" without a year, and the model sometimes picks the
    current year even when that day has passed. A date that is not
    YYYY-MM-DD is returned unchanged (the checks deal with it).
    """
    try:
        original = date.fromisoformat(day)
    except (TypeError, ValueError):
        return day
    found, year = original, original.year
    while found < today:
        year += 1
        try:
            found = original.replace(year=year)
        except ValueError:  # 29 February in a year without it: try the next year
            continue
    return found.isoformat()


MONTHS = {
    name: number
    for number, names in enumerate(
        [("january", "januar"), ("february", "februar"), ("march", "märz", "maerz"), ("april",),
         ("may", "mai"), ("june", "juni"), ("july", "juli"), ("august",), ("september",),
         ("october", "oktober"), ("november",), ("december", "dezember")],
        start=1,
    )
    for name in names
}
_MONTH = "(" + "|".join(MONTHS) + ")"
# Dates with a year, as they appear in drafts: 2027-01-13, 13 January 2027,
# 13. Januar 2027, January 13, 2027, and a month alone: February 2026.
DATE_PATTERNS = [
    (re.compile(r"\b(\d{4})-(\d{2})-(\d{2})\b"), ("y", "m", "d")),
    (re.compile(r"\b(\d{1,2})(?:st|nd|rd|th)?\.?\s+" + _MONTH + r",?\s+(\d{4})\b", re.I), ("d", "M", "y")),
    (re.compile(_MONTH + r"\s+(\d{1,2})(?:st|nd|rd|th)?,?\s+(\d{4})\b", re.I), ("M", "d", "y")),
    (re.compile(_MONTH + r"\s+(\d{4})\b", re.I), ("M", "y")),
]


def past_dates_in(text: str | None, today: date) -> list[str]:
    """The dates with a year in a text that are already over, as written,
    e.g. ["13 January 2026", "February 2026"]. Used to warn next to a draft
    (`case_view`), because a model may still write a wrong year. A month
    alone counts as over when its last day has passed."""
    found = []
    for pattern, parts in DATE_PATTERNS:
        for match in pattern.finditer(text or ""):
            values = dict(zip(parts, match.groups()))
            month = MONTHS.get(values["M"].lower()) if "M" in values else int(values["m"])
            year = int(values["y"])
            try:
                if "d" in values:
                    over = date(year, month, int(values["d"])) < today
                else:  # a whole month: over once the next month has begun
                    over = (year, month) < (today.year, today.month)
            except ValueError:
                continue  # not a real date (e.g. 2027-13-45)
            # A month alone ("January 2026") inside a full date found before is
            # the same date: not listed twice.
            if over and not any(match.group(0) in earlier for earlier in found):
                found.append(match.group(0))
    return found


def dates_in_future(event: dict, today: date) -> tuple[dict, list[str]]:
    """Move every date of the event (the first one and the further sessions)
    into the future. Returns the event and a note per moved date."""
    moved = []

    def fix(day):
        new = next_occurrence(day, today)
        if new != day:
            moved.append(f"{day} -> {new}")
        return new

    event = {**event, "date": fix(event.get("date"))}
    event["further_sessions"] = [
        {**session, "date": fix(session.get("date"))} for session in event.get("further_sessions") or []
    ]
    return event, moved


def apply_staff_details(event: dict, staff: dict | None) -> tuple[dict, list[str]]:
    """Lay the values a volunteer set over the details read from the emails.

    A staff value wins and counts as settled (it leaves `in_discussion`).
    Returns the new details and, for every value the emails name differently,
    a short note (e.g. the organiser proposed another date after the call).
    """
    staff = staff or {}
    differ = [
        f"{name}: the emails say '{event[name]}', staff set '{value}' (the staff value is used)"
        for name, value in staff.items()
        if event.get(name) is not None and event.get(name) != value
    ]
    merged = {**event, **staff}
    merged["in_discussion"] = [name for name in event.get("in_discussion", []) if name not in staff]
    return merged, differ


def unsettled_details(event: dict | None) -> list[str]:
    """Return the names of the mandatory details that are still in discussion."""
    return [name for name in MANDATORY_DETAILS if detail_status(event, name) == "in_discussion"]


class KnowledgeNote(BaseModel):
    """One piece of Kulturraum information found in a volunteer's review input.

    Written by `check_reviewer_input`; the volunteer then keeps, edits or
    discards it. A kept fact goes to the long-term memory (`memory.py`). The field
    descriptions are sent to the model.
    """

    kind: Literal["new", "temporary", "conflict"] = Field(
        description=(
            "'new': a fact the documents do not contain yet. "
            "'temporary': true only for a period (this week, until a date, in "
            "January, over Christmas, currently). 'conflict': contradicts what a "
            "document says."
        )
    )
    fact: str = Field(
        description=(
            "What the volunteer says, as one short sentence in English, ready "
            "to store. For a conflict, the volunteer's version, not the document's."
        )
    )
    until: str | None = Field(
        None,
        description=(
            "The last day it is valid, as YYYY-MM-DD, whenever the period has a "
            "known end (e.g. 'closed in January 2027' -> 2027-01-31). Otherwise empty."
        ),
    )
    source_document: str | None = Field(
        None, description="For 'conflict': the name of the document it contradicts."
    )
    source_quote: str | None = Field(
        None, description="For 'conflict': the exact sentence of that document."
    )
    question: str | None = Field(
        None,
        description=(
            "For 'conflict': one short question to the volunteer, e.g. 'Is this "
            "a permanent change or only an exception for this event?'"
        ),
    )


class KnowledgeNotes(BaseModel):
    """What `check_reviewer_input` found in one review input; usually nothing."""

    notes: list[KnowledgeNote] = Field(default_factory=list)
    changes_case: bool = Field(
        default=False,
        description=(
            "True if the input changes what we know or decide about THIS event: "
            "a date or time, the number of people, equipment, an approval of "
            "something a check doubted (e.g. 'the overlap is fine', '35 people "
            "is fine'), or an instruction to confirm or decline it. Also True if "
            "the volunteer's own version of the reply states such a thing. False "
            "for changes of wording, tone, length or politeness only, and for "
            "changes to other events in the calendar."
        ),
    )
    staff_decision: Literal["confirm", "decline"] | None = Field(
        default=None,
        description=(
            "'confirm' if the volunteer tells you to confirm the event ('all "
            "fine, confirm it', 'send the confirmation'), or their own version "
            "of the reply confirms the event. 'decline' if they tell you to "
            "decline it, or their version declines it. Otherwise empty, also "
            "when they only ask the organiser something or change the wording."
        ),
    )
    off_topic: str | None = Field(
        None,
        description=(
            "Leave empty in the normal case: the volunteer changes the reply, "
            "or tells you something about the Kulturraum, its room, calendar, "
            "events, or the people involved. Fill in only if the input asks "
            "the assistant for something that has nothing to do with this "
            "email or the Kulturraum, for example advice on investments, law "
            "or health, private information about a person, general knowledge "
            "questions, or writing an unrelated text. Then: one short sentence "
            "in English naming what was asked."
        ),
    )


class GeneralAnswer(BaseModel):
    """The answer to an email that is not a request to host an event.

    Written by `answer_general_request`. The field descriptions are sent to
    the model.
    """

    reply: str = Field(description="The email to send, in English (for now, whatever the language of the emails).")
    notes: str = Field(
        description=(
            "Two to four sentences in English for the volunteer: what the "
            "sender wants, which documents you used, and what you could not answer."
        )
    )
    needs_human: bool = Field(
        description=(
            "True if the documents do not fully answer the email, if it is "
            "about money, commitments, health, safety, something sensitive, "
            "commercial, unclear or unusual, or if the handling guide says a "
            "person must decide."
        )
    )
    confidence: float = Field(ge=0.0, le=1.0, description="How sure you are, from 0.0 to 1.0.")
    conflicts: list[str] = Field(
        default_factory=list,
        description=(
            "Places where two documents disagree on something that matters "
            "here, naming both documents. Empty if they agree."
        ),
    )


class Revision(BaseModel):
    """What `revise_draft` hands back after following the volunteer's feedback."""

    draft: str = Field(
        description=(
            "The complete new text of the email, ready to send. Only the "
            "email: no comments about what you changed."
        )
    )


# "answer" and "cancel" are the decisions on the general path; the other three
# come from `decide`.
Decision = Literal["confirm", "ask_back", "decline", "answer", "cancel"]


class CaseState(TypedDict):
    # The conversation. Organiser emails are human messages, replies approved
    # by a volunteer are AI messages. `add_messages` is the reducer: returned
    # messages are APPENDED to the list instead of replacing it.
    messages: Annotated[list, add_messages]

    # What the conversation is mainly about (see `app/triage.py`), with one
    # sentence of explanation. Decides the path through the graph.
    category: str | None
    category_reason: str | None

    # Set at the start of every run by `classify_email`:
    # - the calendar entry of this case, if its event is confirmed and in the
    #   calendar (a dict, see `app/calendar_store.py`), otherwise None;
    # - the path this run takes: "event" (details, checks, decision) or
    #   "general" (answered from the documents). A request to host an event
    #   takes the event path until it is confirmed; later emails about the
    #   confirmed event are answered on the general path, unless they ask to
    #   change it (`changing`).
    calendar_event: dict | None
    # All calendar entries of this case, earliest first: an event with several
    # dates has one entry per date. `calendar_event` is the first of them.
    calendar_events: list[dict] | None
    path: Literal["event", "general"] | None
    # The change round of a confirmed event: True from the email that asks to
    # change it (another date, more people, ...) until the change is confirmed,
    # declined or withdrawn. `event` then holds the details as requested,
    # `confirmed_event` those that were confirmed before, and the calendar
    # keeps the old entries until the change is confirmed (`add_to_calendar`).
    changing: bool | None
    confirmed_event: dict | None
    # The organiser cancels the event, or withdraws the request: "requested"
    # from that email on, "done" once a volunteer sent the confirmation of it
    # and the calendar entries are deleted. None otherwise.
    cancellation: Literal["requested", "done"] | None

    # Set by `classify_email`: True if a first short reply has to be sent in
    # this run. That is when the answer will take the team some days and no
    # first reply was sent in this case before.
    first_reply_needed: bool | None

    # The first short reply that was sent (step 1). Written once per case.
    acknowledgement: str | None

    # What is known about the event (an EventDetails dict), and the names of
    # the mandatory details that are still missing. Both are rewritten every
    # time an email arrives.
    event: dict | None
    missing: list[str]

    # One key per check. The four checks run in parallel, and separate keys
    # mean they never write to the same place. Each holds a CheckResult dict.
    values_check: dict | None
    calendar_check: dict | None
    infrastructure_check: dict | None
    # What the past email conversations say (a PastEmailsCheck dict, with the
    # exact text of a reply to build on under "reusable_reply"). None if the
    # search over past emails is not set up. It informs; it does not decide.
    past_emails_check: dict | None

    # For an email that is not an event request: what `answer_general_request`
    # found (a GeneralAnswer dict without the reply, which goes to `draft`).
    general_check: dict | None

    # The mandatory details that have a value which is not settled yet.
    in_discussion: list[str]

    # Set by `decide` from the missing details and the three checks, or
    # "answer" or "cancel" on the general path.
    decision: Decision | None
    # Who made the decision in `decide`: "checks" (the rules over the check
    # results) or "staff" (a volunteer said "confirm it" or "decline it").
    # A confirmed event shows "confirmed by staff" when staff decided.
    decided_by: Literal["checks", "staff"] | None
    uncertain: bool  # True if any check had low confidence

    # The reply waiting for review, and the reviewer's change request, if any.
    draft: str | None
    feedback: str | None

    # The volunteer's last "edit" or "revise" answer, kept while it is checked
    # against the Kulturraum information, and the notes that check found
    # (KnowledgeNote dicts). Both are cleared when the review continues.
    review_answer: dict | None
    knowledge_notes: list[dict] | None

    # A message for the volunteer next to the draft, e.g. why a change request
    # was not carried out. Cleared with the volunteer's next answer.
    review_note: str | None

    # What volunteers said about this case in their reviews, e.g. "35 people
    # is fine" or "confirm it". Staff words prevail over the documents for
    # this case. Each note is {"after": n, "text": ...}: it is shown to the
    # models after the n-th email of the conversation (`conversation_text`).
    # `operator.add` appends; "Start over" deletes the whole case.
    staff_notes: Annotated[list[dict], operator.add]

    # Set by `check_reviewer_input`: True if the volunteer's input changes the
    # case, so the details and checks run again (the re-check).
    changes_case: bool | None
    # While a re-check runs: whose text it keeps ("edit": the volunteer's own
    # version; "revise": the rewritten draft), and the decision before it.
    # `route_by_decision` reads both. Cleared by `human_review`.
    recheck: Literal["edit", "revise"] | None
    decision_before: str | None
    # While a re-check runs: what the volunteer decided ("confirm it",
    # "decline it", or a version of the reply that does so). `decide` follows
    # it instead of the checks: staff words prevail. Cleared with the re-check.
    staff_decision: Literal["confirm", "decline"] | None

    # Facts from the volunteer's input that were used for this case but not
    # stored as temporary information ("Only for this case" in the review of
    # facts). The interface warns about them before sending.
    unstored_facts: list[str] | None

    # Event details a volunteer set in the right column ("Edit details"), e.g.
    # agreed on the phone: {"date": "2027-01-30", "start_time": "14:00"}.
    # They are laid over what the model reads from the emails, every time
    # (`extract_event_details`), and count as settled. Cleared field by field
    # when the volunteer empties it again.
    staff_details: dict | None
    # Where a later email names something else than a value staff set, e.g.
    # "date: the emails say 2027-02-06, staff set 2027-01-30". Shown under
    # "Staff to decide"; the staff value is still used.
    staff_detail_conflicts: list[str] | None
    # How many replies with questions were sent to the organiser. From
    # `question_rounds_to_staff` (a setting) on, the case goes to staff.
    questions_sent: int | None
    # The doubts staff accepted with "Accept" in the right column, as keys:
    # "detail:date", "check:infrastructure_check", "series", ... (see
    # `accepted` in nodes.py). They no longer count in `decide`. Cleared by
    # `classify_email` with every new email: what it says is judged again.
    accepted: list[str] | None
    # Dates of the confirmed event that `add_to_calendar` could not enter
    # (e.g. "2027-02-27 (bad time)"). The right column warns about them
    # instead of showing the confirmation sign.
    calendar_failed: list[str] | None
    # Set when a volunteer pressed "Send without confirming yet": the reply
    # is sent, but the event does not go into the calendar (`route_after_sending`).
    send_only: bool | None

    # Where the case stands: "in_review", "reply_sent", "event_confirmed"
    # (confirmation sent and event in the calendar), "event_cancelled" or
    # "handled_manually".
    status: str | None

    # Trail of what happened, for the volunteer. `operator.add` is the reducer:
    # lists are joined, so the parallel checks can all add a line in one step.
    steps: Annotated[list[str], operator.add]
