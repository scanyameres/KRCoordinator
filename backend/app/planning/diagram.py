"""The diagrams of the graph, for the interface.

- `compact_diagram`: the main page. Four numbered stage boxes, readable
  labels for volunteers, and arrows along fixed, hand-drawn routes. The API
  sends it as plain data (boxes, nodes, arrows with their points), and the
  interface draws it as SVG (frontend/src/components/CompactDrawing.jsx).
- `graph_diagram_detailed`: the admin page. Every node and edge with its
  real name, as Mermaid text; Mermaid places everything itself.

Both take the nodes and edges from LangGraph, so they always show the real
graph. The compact one adds only *where* things are drawn (`NODE_PLACES`,
`ROUTES`). A new node or edge therefore needs a place here: until it has
one, a node is left out and an edge is drawn as a plain straight line, and
the log says so.
"""

import logging
from dataclasses import dataclass

log = logging.getLogger(__name__)

# The labels of the compact diagram, for volunteers: (English, German).
# The node ids stay the same, so the interface can still colour the nodes.
DIAGRAM_LABELS = {
    "classify_email": ("Sort email", "E-Mail einordnen"),
    "auto_response": ("First short reply", "Erste kurze Antwort"),
    "extract_event_details": ("Read event details", "Veranstaltung erfassen"),
    "answer_general_request": ("Generic question", "Allgemeine Frage"),
    "check_values": ("Values", "Werte"),
    "check_calendar": ("Calendar", "Kalender"),
    "check_infrastructure": ("Infrastructure", "Infrastruktur"),
    "check_past_emails": ("Past emails", "Frühere E-Mails"),
    "decide": ("Decide", "Entscheiden"),
    "draft_confirmation": ("Confirmation", "Zusage"),
    "draft_questions": ("Questions", "Rückfragen"),
    "draft_decline": ("Decline", "Absage"),
    "human_review": ("Human review", "Prüfung durch dich"),
    "check_reviewer_input": ("Read your feedback", "Rückmeldung lesen"),
    "review_knowledge": ("Confirm new facts", "Neue Fakten bestätigen"),
    "revise_draft": ("Rewrite draft", "Entwurf überarbeiten"),
    "send_reply": ("Send reply", "Antwort senden"),
    "add_to_calendar": ("Add to calendar", "In Kalender eintragen"),
}

# What each node does, in one sentence: (English, German). The interface
# shows it when the mouse is over the node, together with what the node did
# for the selected case.
DIAGRAM_DESCRIPTIONS = {
    "classify_email": (
        "Reads the email and sorts it: a request to host an event, or another kind of question.",
        "Liest die E-Mail und ordnet sie ein: Anfrage für eine Veranstaltung oder eine andere Frage.",
    ),
    "auto_response": (
        "Sends a first short reply when the answer will take some days: thanks, and when to expect an answer. Only once per conversation, not for a quick question.",
        "Schickt eine erste kurze Antwort, wenn die Antwort einige Tage braucht: Dank, und wann eine Antwort kommt. Nur einmal pro Unterhaltung, nicht bei einer kurzen Frage.",
    ),
    "extract_event_details": (
        "Collects the details of the event from the conversation (date, time, people, needs) and notes what is missing.",
        "Sammelt die Angaben zur Veranstaltung aus der Unterhaltung (Datum, Zeit, Personen, Bedarf) und merkt sich, was fehlt.",
    ),
    "answer_general_request": (
        "Answers a general question (not event planning) from the Kulturraum documents, the calendar and past emails.",
        "Beantwortet eine allgemeine Frage (keine Veranstaltungsplanung) aus den Kulturraum-Dokumenten, dem Kalender und früheren E-Mails.",
    ),
    "check_values": (
        "Checks whether the event fits the rules and values of the Kulturraum.",
        "Prüft, ob die Veranstaltung zu den Regeln und Werten des Kulturraums passt.",
    ),
    "check_calendar": (
        "Checks whether the wished date is free in the calendar.",
        "Prüft, ob der gewünschte Termin im Kalender frei ist.",
    ),
    "check_infrastructure": (
        "Checks in the Kulturraum documents whether the room and the equipment are enough for the event.",
        "Prüft anhand der Kulturraum-Dokumente, ob Raum und Ausstattung für die Veranstaltung reichen.",
    ),
    "check_past_emails": (
        "Looks for past conversations about similar requests.",
        "Sucht nach früheren Unterhaltungen zu ähnlichen Anfragen.",
    ),
    "decide": (
        "Combines the missing details and the checks into one decision: confirm, ask back or decline.",
        "Fasst die fehlenden Angaben und die Prüfungen zu einer Entscheidung zusammen: zusagen, nachfragen oder absagen.",
    ),
    "draft_confirmation": (
        "Writes the reply that confirms the event.",
        "Schreibt die Antwort, die die Veranstaltung zusagt.",
    ),
    "draft_questions": (
        "Writes the reply that asks for what is still missing or unclear.",
        "Schreibt die Antwort, die nach fehlenden oder unklaren Angaben fragt.",
    ),
    "draft_decline": (
        "Writes the reply that declines the event.",
        "Schreibt die Antwort, die die Veranstaltung absagt.",
    ),
    "human_review": (
        "Waits for a volunteer: approve the draft, edit it, ask for changes, or handle the email by hand.",
        "Wartet auf eine Person aus dem Team: Entwurf freigeben, bearbeiten, Änderungen verlangen oder die E-Mail selbst erledigen.",
    ),
    "check_reviewer_input": (
        "Reads your feedback: looks for new facts in it, and refuses requests that are not the assistant's job.",
        "Liest deine Rückmeldung: sucht darin nach neuen Fakten und lehnt Aufträge ab, die nicht zur Aufgabe des Assistenten gehören.",
    ),
    "review_knowledge": (
        "Asks you to confirm new or contradicting information found in your feedback, before it is remembered.",
        "Bittet dich, neue oder widersprüchliche Informationen aus deiner Rückmeldung zu bestätigen, bevor sie gemerkt werden.",
    ),
    "revise_draft": (
        "Rewrites the draft as you asked. Can also change the calendar on your word.",
        "Überarbeitet den Entwurf nach deinem Wunsch. Kann auf dein Wort hin auch den Kalender ändern.",
    ),
    "send_reply": (
        "Sends the approved reply (simulated in this demo).",
        "Sendet die freigegebene Antwort (in dieser Demo simuliert).",
    ),
    "add_to_calendar": (
        "Puts the confirmed event into the calendar.",
        "Trägt die zugesagte Veranstaltung in den Kalender ein.",
    ),
}

# The tools, and the agents that use them. They are not nodes of the graph:
# they live inside the agents. The detailed diagram draws each tool as a box
# next to its agents; the compact one only adds the tool's icon to the
# agent's label. {tool name: (icon, agents)}
# The interface colours the tool boxes of the detailed diagram by the same
# names (TOOL_NODES in GraphDiagram.jsx).
DIAGRAM_TOOLS = {
    "get_calendar": ("📅", ["check_calendar", "answer_general_request", "revise_draft"]),
    "read_document": ("📄", ["answer_general_request"]),
    "change_calendar": ("✏️", ["revise_draft"]),
    "search_past_emails": ("🔎", ["check_past_emails", "answer_general_request"]),
}

# Icons of nodes that use no tool, only to tell them apart at a glance in
# the compact diagram. check_infrastructure reads the Kulturraum documents
# itself (plain code, not the read_document tool), hence the same icon.
DIAGRAM_ICONS = {"check_values": "❤️", "check_infrastructure": "📄"}


def node_descriptions(language: str = "en") -> dict[str, str]:
    """What each node does, in `language` ("en" or "de"): {node: sentence}."""
    return {
        name: german if language == "de" else english
        for name, (english, german) in DIAGRAM_DESCRIPTIONS.items()
    }


# ---------- The compact diagram: where everything is drawn ----------
#
# Coordinates are pixels of the drawing: x to the right, y downwards, (0, 0)
# at the top left. The interface scales the whole drawing to its panel.
#
#  +-1 Read------+   +-2 Checks---------------+           +-3 Draft--------+   +-4 Human review--------------------------------------+
#  |      o      |   | Values      Calendar   |  Decide   |  Confirmation  |   | Human review   Read your feedback   Send   Calendar  o  |
#  | Sort email  |   | Infrastr.   Past emails|           |  Questions     |   |                                                     |
#  | First reply |   +------------------------+           |  Decline       |   | Rewrite draft  Confirm new facts                    |
#  | Read details|              Generic question          +----------------+   |                                                     |
#  +-------------+                                                             +-----------------------------------------------------+
#
# - All boxes line up at the top. Boxes 2 and 3 are lower than 1 and 4, so
#   the general question fits below them without making the drawing taller.
# - The four checks run in parallel and only one draft is written, so their
#   nodes almost touch (no arrows between them).
# - In box 4 the top row is the way to sending the reply; the bottom row is
#   the rework loop (rewrite the draft, confirm new facts), which leads back
#   up to the review.

NODE_HEIGHT = 28


@dataclass
class Rect:
    """A box or a node: its top left corner, width and height."""

    x: float
    y: float
    w: float
    h: float = NODE_HEIGHT

    def as_dict(self) -> dict:
        return {"x": self.x, "y": self.y, "w": self.w, "h": self.h}


# The four stage boxes: title (English, German), place, and the nodes inside.
STAGE_BOXES = {
    "intake": {
        "title": ("1 · Read", "1 · Lesen"),
        "place": Rect(0, 0, 174, 180),
        "nodes": ["__start__", "classify_email", "auto_response", "extract_event_details"],
    },
    "checks": {
        # Only event requests are checked: other emails go to the general question.
        "title": ("2 · Checks for event planning", "2 · Prüfungen zur Veranstaltung"),
        "place": Rect(204, 0, 270, 110),
        "nodes": ["check_values", "check_infrastructure", "check_calendar", "check_past_emails"],
    },
    "drafts": {
        # Only one of the three is written for each email.
        "title": ("3 · Draft answer for event planning", "3 · Antwortentwurf zur Veranstaltung"),
        "place": Rect(610, 0, 230, 144),
        "nodes": ["draft_confirmation", "draft_questions", "draft_decline"],
    },
    "review": {
        "title": ("4 · Human review", "4 · Prüfung durch Menschen"),
        "place": Rect(870, 0, 750, 180),
        "nodes": [
            "human_review",
            "check_reviewer_input",
            "send_reply",
            "add_to_calendar",
            "__end__",
            "revise_draft",
            "review_knowledge",
        ],
    },
}

# Where each node is drawn. Start and end are small circles.
NODE_PLACES = {
    # 1 Read: one column, an arrow between each two nodes.
    "__start__": Rect(81, 28, 12, 12),
    "classify_email": Rect(12, 52, 150),
    "auto_response": Rect(12, 96, 150),
    "extract_event_details": Rect(12, 140, 150),
    # 2 Checks: two columns of two, 6 pixels apart.
    "check_values": Rect(216, 34, 120),
    "check_infrastructure": Rect(216, 68, 120),
    "check_calendar": Rect(342, 34, 120),
    "check_past_emails": Rect(342, 68, 120),
    # Between box 2 and box 3, and below them.
    "decide": Rect(500, 51, 84),
    "answer_general_request": Rect(454, 152, 176),
    # 3 Draft: one column, 6 pixels apart.
    "draft_confirmation": Rect(663, 34, 124),
    "draft_questions": Rect(663, 68, 124),
    "draft_decline": Rect(663, 102, 124),
    # 4 Human review: the top row (y 46) leads to sending, the bottom row
    # (y 128) is the rework loop.
    "human_review": Rect(890, 46, 166),
    "check_reviewer_input": Rect(1096, 46, 146),
    "send_reply": Rect(1282, 46, 112),
    "add_to_calendar": Rect(1432, 46, 140),
    "__end__": Rect(1593, 53, 14, 14),
    "revise_draft": Rect(890, 128, 166),
    "review_knowledge": Rect(1096, 128, 146),
}

# The route of every arrow: the points it passes through, from its start to
# the tip of the arrow. Arrows only run horizontally and vertically.
# An arrow between boxes starts or ends at the box itself when several of
# its nodes would need an arrow ("four checks -> Decide": one arrow from
# box 2), otherwise at the node.
# Two arrows cross once, which no layout of these nodes can avoid: in box 1
# ("First short reply -> Generic question" with "Read event details ->
# Checks") and in box 4 ("Read your feedback -> Rewrite draft" with "Confirm
# new facts -> Human review").
ROUTES = {
    # 1 Read, and out of it.
    ("__start__", "classify_email"): [(87, 40), (87, 52)],
    ("classify_email", "auto_response"): [(87, 80), (87, 96)],
    ("auto_response", "extract_event_details"): [(87, 124), (87, 140)],
    ("extract_event_details", "checks"): [(162, 154), (189, 154), (189, 65), (204, 65)],
    ("auto_response", "answer_general_request"): [(162, 110), (196, 110), (196, 166), (454, 166)],
    # Through the middle, into box 4.
    ("checks", "decide"): [(474, 65), (500, 65)],
    ("decide", "drafts"): [(584, 65), (610, 65)],
    ("drafts", "human_review"): [(840, 54), (890, 54)],
    ("answer_general_request", "human_review"): [(630, 166), (855, 166), (855, 66), (890, 66)],
    # 4 Human review, top row: to sending and the end.
    ("human_review", "check_reviewer_input"): [(1056, 54), (1096, 54)],
    ("check_reviewer_input", "human_review"): [(1096, 66), (1056, 66)],
    ("check_reviewer_input", "send_reply"): [(1242, 60), (1282, 60)],
    ("send_reply", "add_to_calendar"): [(1394, 60), (1432, 60)],
    ("add_to_calendar", "__end__"): [(1572, 60), (1593, 60)],
    # Over the top row: approve (straight to sending), and the two ends.
    ("human_review", "send_reply"): [(1013, 46), (1013, 36), (1318, 36), (1318, 46)],
    ("send_reply", "__end__"): [(1358, 46), (1358, 36), (1600, 36), (1600, 53)],
    ("human_review", "__end__"): [(933, 46), (933, 27), (1600, 27), (1600, 53)],
    # The rework loop, below.
    ("check_reviewer_input", "review_knowledge"): [(1169, 74), (1169, 128)],
    ("check_reviewer_input", "revise_draft"): [(1116, 74), (1116, 110), (1006, 110), (1006, 128)],
    ("review_knowledge", "revise_draft"): [(1096, 142), (1056, 142)],
    ("review_knowledge", "human_review"): [(1136, 128), (1136, 96), (1026, 96), (1026, 74)],
    ("review_knowledge", "send_reply"): [(1242, 142), (1338, 142), (1338, 74)],
    ("revise_draft", "human_review"): [(973, 128), (973, 74)],
}


def _label(name: str, language: str) -> str:
    """A node's label for volunteers, followed by its icons (the tools it
    uses, or its own icon from `DIAGRAM_ICONS`): "Calendar 📅"."""
    english, german = DIAGRAM_LABELS[name]
    icons = DIAGRAM_ICONS.get(name, "")
    icons += "".join(icon for icon, agents in DIAGRAM_TOOLS.values() if name in agents)
    label = german if language == "de" else english
    return f"{label} {icons}" if icons else label


def _straight_line(source: Rect, target: Rect) -> list[tuple[float, float]]:
    """The route of an arrow that has none in `ROUTES` yet: from the middle
    of the source's right side to the middle of the target's left side."""
    return [(source.x + source.w, source.y + source.h / 2), (target.x, target.y + target.h / 2)]


def compact_diagram(graph, language: str = "en") -> dict:
    """Return the compact diagram for the main page, as data to draw:

        {"width", "height",
         "boxes": [{"id", "title", "x", "y", "w", "h"}],
         "nodes": [{"id", "label", "shape", "x", "y", "w", "h"}],
         "edges": [{"source", "target", "dashed", "points": [[x, y], ...]}]}

    Nodes and edges come from LangGraph; places and routes from `NODE_PLACES`
    and `ROUTES`. Dashed arrows are conditional edges and `Command` routes.
    Node ids are the real ones, so the interface can colour the nodes.
    """
    drawn = graph.get_graph()
    box_of = {node: box for box, spec in STAGE_BOXES.items() for node in spec["nodes"]}

    nodes = []
    for name in drawn.nodes:
        if name not in NODE_PLACES:
            log.warning("Diagram: node %s has no place in NODE_PLACES; not drawn", name)
            continue
        shape = {"__start__": "start", "__end__": "end"}.get(name, "box")
        label = "" if shape != "box" else _label(name, language)
        nodes.append({"id": name, "label": label, "shape": shape, **NODE_PLACES[name].as_dict()})

    # Edges between boxes are first gathered per pair of boxes, with the real
    # nodes at each end: {(source, target, dashed): (sources, targets)}.
    gathered = {}
    for edge in drawn.edges:
        if edge.source not in NODE_PLACES or edge.target not in NODE_PLACES:
            continue  # a node that is not drawn
        source, target = edge.source, edge.target
        if box_of.get(source) != box_of.get(target):
            source, target = box_of.get(source, source), box_of.get(target, target)
        sources, targets = gathered.setdefault((source, target, edge.conditional), (set(), set()))
        sources.add(edge.source)
        targets.add(edge.target)

    places = NODE_PLACES | {box: spec["place"] for box, spec in STAGE_BOXES.items()}
    edges = []
    for (source, target, dashed), (sources, targets) in gathered.items():
        # One real node at an end: the arrow starts or ends at that node.
        source = next(iter(sources)) if len(sources) == 1 else source
        target = next(iter(targets)) if len(targets) == 1 else target
        points = ROUTES.get((source, target))
        if points is None:
            log.warning("Diagram: arrow %s -> %s has no route in ROUTES; drawn straight", source, target)
            points = _straight_line(places[source], places[target])
        edges.append({"source": source, "target": target, "dashed": dashed, "points": points})

    boxes = [
        {"id": box, "title": spec["title"][language == "de"], **spec["place"].as_dict()}
        for box, spec in STAGE_BOXES.items()
    ]
    return {
        "width": max(box["x"] + box["w"] for box in boxes),
        "height": max(box["y"] + box["h"] for box in boxes),
        "boxes": boxes,
        "nodes": nodes,
        "edges": edges,
    }


# ---------- The detailed diagram (admin page) ----------


def graph_diagram_detailed(graph) -> str:
    """Return the whole graph as Mermaid text, for the admin page.

    Unlike `compact_diagram`, nothing is packed into boxes: every node and every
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
