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
from langgraph.types import RetryPolicy, default_retry_on

from app.config import CASES_DB
from app.planning import nodes
from app.planning.state import CaseState
from app.settings import get
from app.usage import CostLimitReached

CHECKS = ["check_values", "check_calendar", "check_infrastructure", "check_past_emails"]
DRAFTERS = ["draft_confirmation", "draft_questions", "draft_decline"]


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
    builder.add_edge("classify_email", "auto_response")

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


# How the compact diagram packs nodes into boxes: the four stages of a case.
# Each box has a title (English, German), the nodes inside, and optionally a
# direction for the nodes inside.
#
# The diagram runs left to right, with two columns drawn top to bottom:
# "intake" on the left and "review" on the right (human_review at the top,
# __end__ at the bottom). Mermaid only keeps the direction of a box if no
# node inside it is linked to a node outside; that is why edges that cross
# a box border are drawn from or to the box as a whole (see `graph_diagram`).
DIAGRAM_BOXES = {
    "intake": {
        "title": ("1 · Read", "1 · Lesen"),
        "nodes": ["__start__", "classify_email", "auto_response", "extract_event_details"],
        "direction": "TB",
    },
    "checks": {"title": ("2 · Check", "2 · Prüfen"), "nodes": CHECKS},
    "drafts": {"title": ("3 · Draft", "3 · Entwerfen"), "nodes": DRAFTERS},
    "review": {
        "title": ("4 · Review", "4 · Freigeben"),
        "nodes": [
            "human_review",
            "check_reviewer_input",
            "review_knowledge",
            "revise_draft",
            "send_reply",
            "add_to_calendar",
            "__end__",
        ],
    },
}

# The labels of the compact diagram, for volunteers: (English, German).
# The node ids stay the same, so the interface can still colour the nodes.
DIAGRAM_LABELS = {
    "classify_email": ("Sort email", "E-Mail einordnen"),
    "auto_response": ("First short reply", "Erste kurze Antwort"),
    "extract_event_details": ("Read event details", "Veranstaltung erfassen"),
    "answer_general_request": ("Answer question", "Frage beantworten"),
    "check_values": ("Values", "Werte"),
    "check_calendar": ("Calendar", "Kalender"),
    "check_infrastructure": ("Rooms & equipment", "Räume & Technik"),
    "check_past_emails": ("Past emails", "Frühere E-Mails"),
    "decide": ("Decide", "Entscheiden"),
    "draft_confirmation": ("Confirmation", "Zusage"),
    "draft_questions": ("Questions", "Rückfragen"),
    "draft_decline": ("Decline", "Absage"),
    "human_review": ("Your review", "Deine Prüfung"),
    "check_reviewer_input": ("Read your feedback", "Rückmeldung lesen"),
    "review_knowledge": ("Confirm new facts", "Neue Fakten bestätigen"),
    "revise_draft": ("Rewrite draft", "Entwurf überarbeiten"),
    "send_reply": ("Send reply", "Antwort senden"),
    "add_to_calendar": ("Add to calendar", "In Kalender eintragen"),
}

# The tools, and the agents that use them. They are not nodes of the graph:
# they live inside the agents. The detailed diagram draws each tool as a box
# next to its agents; the compact one only adds the tool's icon to the
# agent's label. {tool name: (icon, agents)}
# The interface colours the tool boxes by the same names (TOOL_NODES in
# GraphDiagram.jsx).
DIAGRAM_TOOLS = {
    "get_calendar": ("📅", ["check_calendar", "answer_general_request", "revise_draft"]),
    "read_document": ("📄", ["answer_general_request"]),
    "change_calendar": ("✏️", ["revise_draft"]),
    "search_past_emails": ("🔎", ["check_past_emails", "answer_general_request"]),
}


def _node_line(name: str, language: str) -> str:
    """One node of the compact diagram, as Mermaid text.

    Start and end are small dots. Every other node is a rounded box with its
    readable label, followed by the icons of the tools it uses:
    check_calendar("Calendar 📅").
    """
    if name == "__start__":
        return "__start__@{ shape: sm-circ }"
    if name == "__end__":
        return "__end__@{ shape: fr-circ }"
    english, german = DIAGRAM_LABELS[name]
    label = german if language == "de" else english
    icons = "".join(icon for icon, agents in DIAGRAM_TOOLS.values() if name in agents)
    return f'{name}("{label} {icons}")' if icons else f'{name}("{label}")'


def graph_diagram(graph, language: str = "en") -> str:
    """Return the graph as Mermaid text, drawn left to right, for the main page.

    LangGraph lists the nodes and edges itself, so the diagram always matches
    the real graph. This function only changes how they are drawn:

    - the nodes named in `DIAGRAM_BOXES` are packed into four numbered stage
      boxes. An edge that crosses the border of a box is drawn from or to the
      box as a whole, so "three checks -> decide" becomes one arrow instead of
      three;
    - the nodes get readable labels (`DIAGRAM_LABELS`) in `language` ("en" or
      "de"), plus the icons of the tools they use (`DIAGRAM_TOOLS`);
    - the gaps between nodes are made smaller.
    """
    box_of = {node: box for box, spec in DIAGRAM_BOXES.items() for node in spec["nodes"]}

    header, nodes, edges = [], [], []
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
            nodes.append(node.group(1))
        else:
            header.append(line.replace("graph TD;", "graph LR;"))
            if "curve:" in line:  # in the settings block: less empty space
                header += ["    nodeSpacing: 18", "    rankSpacing: 28"]

    lines = header
    for box, spec in DIAGRAM_BOXES.items():
        english, german = spec["title"]
        lines.append(f'\tsubgraph {box}["{german if language == "de" else english}"]')
        if "direction" in spec:
            lines.append(f"\t\tdirection {spec['direction']}")
        lines += [f"\t\t{_node_line(name, language)}" for name in spec["nodes"]]
        lines.append("\tend")
    lines += [f"\t{_node_line(name, language)}" for name in nodes if name not in box_of]
    lines += edges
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
    # A tool is drawn as a box with double sides: get_calendar[["📅 get_calendar (tool)"]]
    lines += [f'\t{tool}[["{icon} {tool} (tool)"]]' for tool, (icon, _agents) in DIAGRAM_TOOLS.items()]
    lines += [
        f"\t{agent} -.- {tool};"
        for tool, (_icon, agents) in DIAGRAM_TOOLS.items()
        for agent in agents
    ]
    return "\n".join(lines) + "\n"
