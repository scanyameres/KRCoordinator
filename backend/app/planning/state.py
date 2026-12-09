"""State of one case, and the shapes of the data the models fill in.

A "case" is one email conversation with one organiser. Its state travels
through the graph: every node reads it and returns only the keys it changes.
The checkpointer saves it after every step under the case's thread_id, so a
case can be paused for review and continued days later.
"""

import operator
from typing import Annotated, Literal

from langgraph.graph.message import add_messages
from pydantic import BaseModel, Field
from typing_extensions import TypedDict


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
            "Two to four sentences in English for the volunteer: what you "
            "found, answers to the organiser's questions, and what is missing."
        )
    )
    confidence: float = Field(
        ge=0.0,
        le=1.0,
        description="How sure you are, from 0.0 to 1.0. Use a low value if the email is vague.",
    )


class EventDetails(BaseModel):
    """The facts about the proposed event, collected from the conversation.

    Every field starts empty (None) and is only filled with what the organiser
    actually wrote. The field descriptions are sent to the model.
    """

    title: str | None = Field(None, description="Short name or type of the event, e.g. 'Reading with discussion'.")
    description: str | None = Field(None, description="One sentence in English on what happens at the event.")
    organiser_name: str | None = Field(None, description="Name of the person or group organising.")
    organiser_contact: str | None = Field(None, description="Email address or phone number of the organiser.")
    date: str | None = Field(
        None,
        description=(
            "The one specific date the organiser asked for or agreed to, as "
            "YYYY-MM-DD. Leave empty if only a rough period or several options "
            "were named."
        ),
    )
    start_time: str | None = Field(None, description="Start time as HH:MM (24 hours).")
    end_time: str | None = Field(None, description="End time as HH:MM (24 hours).")
    expected_people: str | None = Field(None, description="Expected number of people, e.g. '30' or '20 to 30'.")
    open_to_everyone: bool | None = Field(
        None, description="True if the event is public, False if it is for invited guests only. Empty if not said."
    )
    free_entry: bool | None = Field(None, description="True if entry is free, False if it costs money. Empty if not said.")
    equipment: str | None = Field(None, description="Furniture and technology the organiser asked for.")
    recurrence: str | None = Field(None, description="How often the event should take place, e.g. 'once' or 'monthly'.")


# The details that must be known before an event can be confirmed. The other
# fields of EventDetails (equipment, recurrence) are optional.
MANDATORY_DETAILS = [
    "title",
    "description",
    "organiser_name",
    "organiser_contact",
    "date",
    "start_time",
    "end_time",
    "expected_people",
    "open_to_everyone",
    "free_entry",
]


def missing_details(event: dict | None) -> list[str]:
    """Return the names of the mandatory details that are still empty."""
    event = event or {}
    return [name for name in MANDATORY_DETAILS if event.get(name) is None]


Decision = Literal["confirm", "ask_back", "decline"]


class CaseState(TypedDict):
    # The conversation. Organiser emails are human messages, replies approved
    # by a volunteer are AI messages. `add_messages` is the reducer: returned
    # messages are APPENDED to the list instead of replacing it.
    messages: Annotated[list, add_messages]

    # Short reply sent while the proposal is processed (step 1). Written once.
    acknowledgement: str | None

    # What is known about the event (an EventDetails dict), and the names of
    # the mandatory details that are still missing. Both are rewritten every
    # time an email arrives.
    event: dict | None
    missing: list[str]

    # One key per check. The three checks run in parallel, and separate keys
    # mean they never write to the same place. Each holds a CheckResult dict.
    values_check: dict | None
    calendar_check: dict | None
    infrastructure_check: dict | None

    # Set by `decide` from the missing details and the three checks.
    decision: Decision | None
    uncertain: bool  # True if any check had low confidence

    # The reply waiting for review, and the reviewer's change request, if any.
    draft: str | None
    feedback: str | None

    # Where the case stands: "in_review", "reply_approved" or "handled_manually".
    status: str | None

    # Trail of what happened, for the volunteer. `operator.add` is the reducer:
    # lists are joined, so the parallel checks can all add a line in one step.
    steps: Annotated[list[str], operator.add]
