"""The event-planning graph: how the nodes are connected.

    START
      |
    acknowledge                    (only writes something for a new case)
      |
    extract_event_details          (fills in the event details, lists what is missing)
      |
      +--> check_values ---------+
      +--> check_calendar -------+   the three checks run in parallel
      +--> check_infrastructure -+
                                 |
                               decide               (waits for all three)
                                 |
              +------------------+------------------+   conditional edge
              v                  v                  v
      draft_confirmation   draft_questions    draft_decline
              +------------------+------------------+
                                 v
                           human_review  <----------- revise_draft
                             |    |                         ^
                approve/reject    | edit / revise           |
                            END   v                         |
                        check_reviewer_input ---------------+  or END  (nothing found)
                                  |
                                  v  facts found: new, temporary or contradicting
                          review_knowledge -------> revise_draft, END,
                                                    or back to human_review

human_review, check_reviewer_input and review_knowledge route themselves with
`Command`; their possible next steps are named in their return types.

One run of the graph handles one incoming email. When the organiser answers,
the graph runs again on the same thread_id, and the saved state gives it the
whole conversation.
"""

import sqlite3

from langgraph.checkpoint.sqlite import SqliteSaver
from langgraph.graph import START, StateGraph
from langgraph.types import RetryPolicy

from app.config import CASES_DB
from app.planning import nodes
from app.planning.state import CaseState

CHECKS = ["check_values", "check_calendar", "check_infrastructure"]
DRAFTERS = ["draft_confirmation", "draft_questions", "draft_decline"]


def build_graph(checkpointer=None):
    """Assemble and compile the graph.

    Without an argument, the state of every case is saved to the local SQLite
    file `CASES_DB`, so cases survive a restart of the program.
    """
    # Nodes that call a model are tried up to three times (network hiccups).
    retry = RetryPolicy(max_attempts=3)

    builder = StateGraph(CaseState)
    builder.add_node("acknowledge", nodes.acknowledge, retry_policy=retry)
    builder.add_node("extract_event_details", nodes.extract_event_details, retry_policy=retry)
    builder.add_node("check_values", nodes.check_values, retry_policy=retry)
    builder.add_node("check_calendar", nodes.check_calendar, retry_policy=retry)
    builder.add_node("check_infrastructure", nodes.check_infrastructure, retry_policy=retry)
    builder.add_node("decide", nodes.decide)
    builder.add_node("draft_confirmation", nodes.draft_confirmation, retry_policy=retry)
    builder.add_node("draft_questions", nodes.draft_questions, retry_policy=retry)
    builder.add_node("draft_decline", nodes.draft_decline, retry_policy=retry)
    builder.add_node("human_review", nodes.human_review)
    builder.add_node("revise_draft", nodes.revise_draft, retry_policy=retry)
    builder.add_node("check_reviewer_input", nodes.check_reviewer_input, retry_policy=retry)
    # No retry here: this node writes to the knowledge files after the pause.
    builder.add_node("review_knowledge", nodes.review_knowledge)

    builder.add_edge(START, "acknowledge")
    builder.add_edge("acknowledge", "extract_event_details")

    # Fan-out: three edges from the same node start the checks in parallel.
    for check in CHECKS:
        builder.add_edge("extract_event_details", check)

    # Fan-in: a list of sources means "decide" waits until all of them are done.
    builder.add_edge(CHECKS, "decide")

    # Conditional edge: the router reads the decision from the state.
    builder.add_conditional_edges("decide", nodes.route_by_decision, DRAFTERS)

    for drafter in DRAFTERS:
        builder.add_edge(drafter, "human_review")

    # human_review, check_reviewer_input and review_knowledge have no outgoing
    # edges here: they route themselves with Command. revise_draft leads back
    # to the review.
    builder.add_edge("revise_draft", "human_review")

    if checkpointer is None:
        CASES_DB.parent.mkdir(exist_ok=True)
        # check_same_thread=False: the parallel checks run in worker threads.
        checkpointer = SqliteSaver(sqlite3.connect(CASES_DB, check_same_thread=False))

    return builder.compile(checkpointer=checkpointer)


def graph_diagram(graph) -> str:
    """Return the graph as Mermaid text, drawn left to right, for the interface.

    LangGraph draws the nodes and edges itself, so the diagram always matches
    the real graph. Two things are added by hand: the direction, and the
    calendar tool, which lives inside the `check_calendar` agent and is
    therefore not a node of this graph.
    """
    lines = graph.get_graph().draw_mermaid().splitlines()
    # Drop LangGraph's colours; the interface sets its own.
    lines = [line for line in lines if "classDef" not in line]
    text = "\n".join(lines).replace("graph TD;", "graph LR;")
    return text + '\n\tcheck_calendar -.- get_calendar[["get_calendar (tool)"]];\n'
