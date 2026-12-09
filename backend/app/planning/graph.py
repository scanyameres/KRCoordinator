"""The event-planning graph: how the nodes are connected.

    START
      |
    classify_email                 (triage: what is the conversation about?)
      |
    auto_response                  (first short reply; only for a new case)
      |
      +-- not an event request --> answer_general_request --> human_review
      |   (conditional edge)       (agent: reads documents, writes the reply)
      v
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

One run of the graph handles one incoming email. When the organiser answers,
the graph runs again on the same thread_id, and the saved state gives it the
whole conversation.

A confirmed event is put into the calendar, and the planning is done. Later
emails in the same conversation skip the checks: `classify_email` finds the
calendar entry and sends them to `answer_general_request`.
"""

import re
import sqlite3

from langgraph.checkpoint.sqlite import SqliteSaver
from langgraph.graph import END, START, StateGraph
from langgraph.types import RetryPolicy

from app.config import CASES_DB
from app.planning import nodes
from app.planning.state import CaseState
from app.settings import get

CHECKS = ["check_values", "check_calendar", "check_infrastructure"]
DRAFTERS = ["draft_confirmation", "draft_questions", "draft_decline"]


def build_graph(checkpointer=None):
    """Assemble and compile the graph.

    Without an argument, the state of every case is saved to the local SQLite
    file `CASES_DB`, so cases survive a restart of the program.
    """
    # Nodes that call a model are tried several times (network hiccups). The
    # number is a setting; the graph is built again when it changes (api.py).
    retry = RetryPolicy(max_attempts=get("retry_attempts"))

    builder = StateGraph(CaseState)
    builder.add_node("classify_email", nodes.classify_email, retry_policy=retry)
    builder.add_node("auto_response", nodes.auto_response, retry_policy=retry)
    builder.add_node("answer_general_request", nodes.answer_general_request, retry_policy=retry)
    builder.add_node("extract_event_details", nodes.extract_event_details, retry_policy=retry)
    builder.add_node("check_values", nodes.check_values, retry_policy=retry)
    builder.add_node("check_calendar", nodes.check_calendar, retry_policy=retry)
    builder.add_node("check_infrastructure", nodes.check_infrastructure, retry_policy=retry)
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
    builder.add_edge("classify_email", "auto_response")

    # Conditional edge: an event request goes on to the checks, anything else
    # to the agent that answers from the documents.
    builder.add_conditional_edges(
        "auto_response",
        nodes.route_by_category,
        ["extract_event_details", "answer_general_request"],
    )
    builder.add_edge("answer_general_request", "human_review")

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

    # Conditional edge: a sent confirmation goes on to the calendar.
    builder.add_conditional_edges(
        "send_reply", nodes.route_after_sending, ["add_to_calendar", END]
    )
    builder.add_edge("add_to_calendar", END)

    if checkpointer is None:
        CASES_DB.parent.mkdir(exist_ok=True)
        # check_same_thread=False: the parallel checks run in worker threads.
        checkpointer = SqliteSaver(sqlite3.connect(CASES_DB, check_same_thread=False))

    return builder.compile(checkpointer=checkpointer)


# How the diagram packs nodes into boxes, to stay compact. Each box has a
# title, the nodes inside, and optionally a prefix that is left out of the
# node labels (the title carries it) and a direction for the nodes inside.
#
# The diagram runs left to right, with two columns drawn top to bottom:
# "intake" on the left and "review" on the right (human_review at the top,
# __end__ at the bottom). Mermaid only keeps the direction of a box if no
# node inside it is linked to a node outside; that is why edges that cross
# a box border are drawn from or to the box as a whole (see `graph_diagram`),
# and why revise_draft has its own copy of the get_calendar tool.
DIAGRAM_BOXES = {
    "intake": {
        "title": " ",
        "nodes": ["__start__", "classify_email", "auto_response", "extract_event_details"],
        "direction": "TB",
    },
    "checks": {"title": "check_", "nodes": CHECKS, "prefix": "check_"},
    "drafts": {"title": "draft_", "nodes": DRAFTERS, "prefix": "draft_"},
    "review": {
        "title": " ",
        "nodes": [
            "human_review",
            "check_reviewer_input",
            "review_knowledge",
            "revise_draft",
            "revise_get_calendar",
            "change_calendar",
            "send_reply",
            "add_to_calendar",
            "__end__",
        ],
        "direction": "TB",
    },
}

# The tools, drawn next to the agents that use them. They are not nodes of
# the graph: they live inside the agents. {node id: (tool name, agents)}
# The interface colours them by the same ids (TOOL_NODES in GraphDiagram.jsx).
DIAGRAM_TOOLS = {
    "get_calendar": ("get_calendar", ["check_calendar", "answer_general_request"]),
    "read_document": ("read_document", ["answer_general_request"]),
    "revise_get_calendar": ("get_calendar", ["revise_draft"]),
    "change_calendar": ("change_calendar", ["revise_draft"]),
}


def graph_diagram(graph) -> str:
    """Return the graph as Mermaid text, drawn left to right, for the interface.

    LangGraph lists the nodes and edges itself, so the diagram always matches
    the real graph. This function only changes how they are drawn:

    - the nodes named in `DIAGRAM_BOXES` are packed into boxes. An edge that
      crosses the border of a box is drawn from or to the box as a whole, so
      "three checks -> decide" becomes one arrow instead of three;
    - the gaps between nodes are made smaller;
    - the tools in `DIAGRAM_TOOLS` are added by hand. They live inside the
      three agents (`check_calendar`, `answer_general_request` and
      `revise_draft`) and are therefore not nodes of this graph.
    """
    box_of = {node: box for box, spec in DIAGRAM_BOXES.items() for node in spec["nodes"]}

    header, nodes, edges = [], {}, []
    for line in graph.get_graph().draw_mermaid().splitlines():
        edge = re.match(r"\t(\w+) (-->|-\.->) (\w+);", line)
        node = re.match(r"\t(\w+)[(\[]", line)
        if "classDef" in line:
            continue  # drop LangGraph's colours; the interface sets its own
        if edge:
            source, arrow, target = edge.groups()
            # An edge between two boxes, or a box and a node, starts or ends
            # at the box. Edges inside one box stay as they are.
            if box_of.get(source) != box_of.get(target):
                source, target = box_of.get(source, source), box_of.get(target, target)
            if (new := f"\t{source} {arrow} {target};") not in edges:
                edges.append(new)
        elif node:
            nodes[node.group(1)] = line
        else:
            header.append(line.replace("graph TD;", "graph LR;"))
            if "curve:" in line:  # in the settings block: less empty space
                header += ["    nodeSpacing: 18", "    rankSpacing: 28"]

    # A tool is drawn as a box with double sides: get_calendar[["get_calendar (tool)"]]
    for tool_id, (tool, _agents) in DIAGRAM_TOOLS.items():
        nodes[tool_id] = f'\t{tool_id}[["{tool} (tool)"]]'

    lines = header
    for box, spec in DIAGRAM_BOXES.items():
        lines.append(f'\tsubgraph {box}["{spec["title"]}"]')
        if "direction" in spec:
            lines.append(f"\t\tdirection {spec['direction']}")
        for name in spec["nodes"]:
            if "prefix" in spec:  # "check_values" is labelled "values"
                lines.append(f"\t\t{name}({name.removeprefix(spec['prefix'])})")
            else:
                lines.append("\t" + nodes[name])
        lines.append("\tend")
    lines += [line for name, line in nodes.items() if name not in box_of]
    lines += edges
    lines += [
        f"\t{agent} -.- {tool_id};"
        for tool_id, (_tool, agents) in DIAGRAM_TOOLS.items()
        for agent in agents
    ]
    return "\n".join(lines) + "\n"


def graph_diagram_detailed(graph) -> str:
    """Return the whole graph as Mermaid text, for the admin page.

    Unlike `graph_diagram`, nothing is packed into boxes: every node and every
    edge as LangGraph knows them (dotted arrows are conditional edges and
    `Command` routes), plus the tools next to the agents that use them.
    """
    lines = [
        line
        for line in graph.get_graph().draw_mermaid().splitlines()
        if "classDef" not in line  # the interface sets its own colours
    ]
    lines += [f'\t{tool_id}[["{tool} (tool)"]]' for tool_id, (tool, _agents) in DIAGRAM_TOOLS.items()]
    lines += [
        f"\t{agent} -.- {tool_id};"
        for tool_id, (_tool, agents) in DIAGRAM_TOOLS.items()
        for agent in agents
    ]
    return "\n".join(lines) + "\n"
