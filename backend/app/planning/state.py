"""State of one case, and the shape of a check result.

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


Decision = Literal["confirm", "ask_back", "decline"]


class CaseState(TypedDict):
    # The conversation. Organiser emails are human messages, replies approved
    # by a volunteer are AI messages. `add_messages` is the reducer: returned
    # messages are APPENDED to the list instead of replacing it.
    messages: Annotated[list, add_messages]

    # Short reply sent while the proposal is processed (step 1). Written once.
    acknowledgement: str | None

    # One key per check. The three checks run in parallel, and separate keys
    # mean they never write to the same place. Each holds a CheckResult dict.
    values_check: dict | None
    calendar_check: dict | None
    infrastructure_check: dict | None

    # Set by `decide` from the three checks.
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
