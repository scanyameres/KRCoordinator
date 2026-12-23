"""The event-planning graph: how the nodes are connected.

    START
      |
    classify_email                 (triage: what is the conversation about?)
      |
      +-- asks us for nothing -----> END   (scope check: bill, payment
      |   (conditional edge)               confirmation, spam: "ignored")
      v
    auto_response                  (first short reply; only for a new case)
      |
      +-- not an event request --> answer_general_request --> human_review
      |   (conditional edge)       (agent: reads documents, writes the reply)
      v
    extract_event_details          (fills in the event details, lists what is missing)
      |
      +--> check_values ---------+
      +--> check_calendar -------+   the four checks run in parallel
      +--> check_infrastructure -+
      +--> check_past_emails ----+   (agent: searches past emails, RAG)
                                 |
                               decide               (waits for all four)
                                 |
              +------------------+------------------+   conditional edge
              v                  v                  v
      draft_confirmation   draft_questions    draft_decline
              +------------------+------------------+
                                 v
                           human_review  <----------- revise_draft
                             |    |                         ^
            approve or reject     | edit / revise           |
                             |    v                         |
                             |  check_reviewer_input -------+
                             |    |
                             |    v  facts found: new, temporary or contradicting
                             |  review_knowledge ----> revise_draft,
                             |    |                    or back to human_review
                             v    v
               (reject) END  send_reply ----------------> END
                             ("sends" the final text;      ^
                              simulated for now)           |
                               |                           |
                               +-- a confirmation --> add_to_calendar
                                   (conditional edge)

human_review, check_reviewer_input and review_knowledge route themselves with
`Command`; their possible next steps are named in their return types.

"Save details" in the review, not drawn above:
  changed details  human_review -> extract_event_details -> checks -> decide
                   -> a new draft (details agreed e.g. on the phone)
  only accepted    human_review -> decide -> a new draft (doubts staff
  doubts           accepted, no model call)

One run of the graph handles one incoming email. When the organiser answers,
the graph runs again on the same thread_id, and the saved state gives it the
whole conversation.

A confirmed event is put into the calendar, and the planning is done. Later
emails in the same conversation skip the checks: `classify_email` finds the
calendar entry and sends them to `answer_general_request`. Only an email that
asks to change the event (another date, more people) goes through the details
and the checks again; `add_to_calendar` then moves the entry (a change round,
see `change_round` in nodes.py). If the organiser cancels, the general path
writes the confirmation, and `add_to_calendar` deletes the entries.
"""

import sqlite3

from langgraph.checkpoint.serde.jsonplus import JsonPlusSerializer
from langgraph.checkpoint.sqlite import SqliteSaver
from langgraph.graph import END, START, StateGraph
from langgraph.types import RetryPolicy, default_retry_on

from app.config import CASES_DB
from app.planning import nodes
from app.planning.memory import get_store
from app.planning import state
from app.planning.state import CaseState
from app.settings import get
from app.usage import CostLimitReached

CHECKS = ["check_values", "check_calendar", "check_infrastructure", "check_past_emails"]
DRAFTERS = ["draft_confirmation", "draft_questions", "draft_decline"]


# Our own data types that end up in saved cases: the agents keep their
# structured answers (e.g. a `CheckResult`) in their state, which the
# checkpointer saves. LangGraph only loads types it was told about (besides
# its own and LangChain's); unknown ones give a warning today and will be
# refused by a future version, so saved cases could no longer be opened.
# Add a class here if a new structured answer is introduced.
SAVED_TYPES = [
    state.CheckResult,
    state.PastEmailsCheck,
    state.PastCase,
    state.PastReply,
    state.Session,
    state.EventDetails,
    state.KnowledgeNote,
    state.KnowledgeNotes,
    state.GeneralAnswer,
    state.Revision,
]


def _worth_retrying(error: Exception) -> bool:
    """Which errors of a model node are tried again.

    LangGraph's own rule (network and server errors yes, programming errors
    no), with one addition: when the daily cost limit is reached, trying
    again cannot help.
    """
    return not isinstance(error, CostLimitReached) and default_retry_on(error)


def build_graph(checkpointer=None):
    """Assemble and compile the graph.

    Without an argument, the state of every case is saved to the local SQLite
    file `CASES_DB`, so cases survive a restart of the program.
    """
    # Nodes that call a model are tried several times (network hiccups). The
    # number is a setting; the graph is built again when it changes (api.py).
    retry = RetryPolicy(max_attempts=get("retry_attempts"), retry_on=_worth_retrying)

    builder = StateGraph(CaseState)
    builder.add_node("classify_email", nodes.classify_email, retry_policy=retry)
    builder.add_node("auto_response", nodes.auto_response, retry_policy=retry)
    builder.add_node("answer_general_request", nodes.answer_general_request, retry_policy=retry)
    builder.add_node("extract_event_details", nodes.extract_event_details, retry_policy=retry)
    builder.add_node("check_values", nodes.check_values, retry_policy=retry)
    builder.add_node("check_calendar", nodes.check_calendar, retry_policy=retry)
    builder.add_node("check_infrastructure", nodes.check_infrastructure, retry_policy=retry)
    builder.add_node("check_past_emails", nodes.check_past_emails, retry_policy=retry)
    builder.add_node("decide", nodes.decide)
    builder.add_node("draft_confirmation", nodes.draft_confirmation, retry_policy=retry)
    builder.add_node("draft_questions", nodes.draft_questions, retry_policy=retry)
    builder.add_node("draft_decline", nodes.draft_decline, retry_policy=retry)
    builder.add_node("human_review", nodes.human_review)
    # No retry for the nodes that write to the calendar: a second try could
    # add the same event twice.
    builder.add_node("revise_draft", nodes.revise_draft)
    builder.add_node("add_to_calendar", nodes.add_to_calendar)
    builder.add_node("check_reviewer_input", nodes.check_reviewer_input, retry_policy=retry)
    # No retry here: this node writes to the knowledge files after the pause.
    builder.add_node("review_knowledge", nodes.review_knowledge)
    builder.add_node("send_reply", nodes.send_reply)

    builder.add_edge(START, "classify_email")
    # Conditional edge (scope check): an email that asks the Kulturraum for
    # nothing (a bill, a payment confirmation, spam) ends the run here.
    builder.add_conditional_edges(
        "classify_email", nodes.route_after_triage, ["auto_response", END]
    )

    # Conditional edge: an event request goes on to the checks, anything else
    # to the agent that answers from the documents.
    builder.add_conditional_edges(
        "auto_response",
        nodes.route_by_category,
        ["extract_event_details", "answer_general_request"],
    )
    builder.add_edge("answer_general_request", "human_review")

    # Fan-out: one edge per check from the same node starts them in parallel.
    for check in CHECKS:
        builder.add_edge("extract_event_details", check)

    # Fan-in: a list of sources means "decide" waits until all of them are done.
    builder.add_edge(CHECKS, "decide")

    # Conditional edge: the router reads the decision from the state. After a
    # re-check the volunteer's text is kept: straight back to the review.
    builder.add_conditional_edges("decide", nodes.route_by_decision, [*DRAFTERS, "human_review"])

    for drafter in DRAFTERS:
        builder.add_edge(drafter, "human_review")

    # human_review, check_reviewer_input and review_knowledge have no outgoing
    # edges here: they route themselves with Command (also back to
    # extract_event_details, for the re-check after a volunteer's input).
    # Conditional edge: a rewrite goes back to the review, or into the re-check.
    builder.add_conditional_edges(
        "revise_draft", nodes.route_after_revision, ["extract_event_details", "human_review"]
    )

    # Conditional edge: a sent confirmation goes on to the calendar.
    builder.add_conditional_edges(
        "send_reply", nodes.route_after_sending, ["add_to_calendar", END]
    )
    builder.add_edge("add_to_calendar", END)

    if checkpointer is None:
        CASES_DB.parent.mkdir(exist_ok=True)
        # check_same_thread=False: the parallel checks run in worker threads.
        serializer = JsonPlusSerializer(allowed_msgpack_modules=SAVED_TYPES)
        checkpointer = SqliteSaver(sqlite3.connect(CASES_DB, check_same_thread=False), serde=serializer)

    # Two kinds of memory: the checkpointer keeps the state of each case
    # (short-term, one thread per case); the store keeps what all cases share
    # (long-term: the temporary facts, see `memory.py`).
    return builder.compile(checkpointer=checkpointer, store=get_store())
