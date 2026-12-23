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
    "extract_event_details": ("Process event request", "Event-Anfrage bearbeiten"),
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
        "Rewrites the draft as you asked. Can also change the calendar on your word, after you approve each change.",
        "Überarbeitet den Entwurf nach deinem Wunsch. Kann auf dein Wort hin auch den Kalender ändern, nachdem du jede Änderung bestätigt hast.",
    ),
    "send_reply": (
        "Sends the approved reply (simulated in this demo).",
        "Sendet die freigegebene Antwort (in dieser Demo simuliert).",
    ),
    "add_to_calendar": (
        "Puts the confirmed event into the calendar, moves its entry when a change is confirmed, or deletes it after a cancellation.",
        "Trägt die zugesagte Veranstaltung in den Kalender ein , verschiebt ihren Eintrag bei einer Änderung oder löscht ihn nach einer Absage.",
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

# Icons chosen by hand for the compact diagram, to tell nodes apart at a
# glance. A node listed here shows only these icons, instead of the icons of
# its tools:
# - check_infrastructure reads the Kulturraum documents itself (plain code,
#   not the read_document tool), hence the document icon;
# - revise_draft shows only the pencil (it may change the calendar), not
#   the calendar it reads;
# - a person for the two steps where a volunteer decides;
# - add_to_calendar writes the event into the calendar.
DIAGRAM_ICONS = {
    "check_values": "❤️",
    "check_infrastructure": "📄",
    "revise_draft": "✏️",
    "human_review": "👤",
    "review_knowledge": "👤",
    "add_to_calendar": "📅",
}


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
#  +-1 Read------+   +-2 Checks---------------+           +-3 Draft--------+   +-4 Human review------------------------------+
#  |   o      o  |   | Values      Calendar   |  Decide   |  Confirmation  |   |                 Human review                  |
#  | Sort email  |   | Infrastr.   Past emails|           |  Questions     |   | Rewrite draft   Read your feedback   Calendar |
#  | First reply |   +------------------------+           |  Decline       |   | Confirm facts   Send reply              o     |
#  | Process req.|     Generic question                   +----------------+   |                                               |
#  +-------------+                                                             +-----------------------------------------------+
#
# - All boxes line up at the top. Boxes 2 and 3 are lower than 1 and 4, so
#   the general question fits below them without making the drawing taller.
# - The four checks run in parallel and only one draft is written, so their
#   nodes almost touch (no arrows between them).
# - Box 4 has a main column read from top to bottom (human review, read your
#   feedback, send reply). On its left the rework loop (rewrite the draft,
#   confirm new facts), which leads back up to the review; on its right the
#   calendar, with the end below it: the bottom right of the whole drawing.
# - Ignored emails (a bill, spam: "Sort email -> END") end at a second end
#   dot in box 1 (`EXTRA_ENDS`), instead of an arrow across the whole drawing.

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
        "place": Rect(870, 0, 580, 180),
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
    # Between box 2 and box 3, and centred below box 2: the general question
    # takes the place of the checks for an email that is not an event request.
    "decide": Rect(500, 51, 84),
    "answer_general_request": Rect(251, 152, 176),
    # 3 Draft: one column, 6 pixels apart.
    "draft_confirmation": Rect(663, 34, 124),
    "draft_questions": Rect(663, 68, 124),
    "draft_decline": Rect(663, 102, 124),
    # 4 Human review: the main column in the middle (x 1086, rows at y 34,
    # 88 and 142), the rework loop on its left, the calendar and end on its
    # right. The left column starts in the second row, so the arrows coming
    # from boxes 3 and the general question reach the review straight.
    "human_review": Rect(1086, 34, 150),
    "check_reviewer_input": Rect(1086, 88, 150),
    "send_reply": Rect(1086, 142, 150),
    "revise_draft": Rect(896, 88, 150),
    "review_knowledge": Rect(896, 142, 150),
    "add_to_calendar": Rect(1276, 88, 140),
    "__end__": Rect(1339, 149, 14, 14),  # bottom right: the last thing drawn
}

# A node whose arrow to the end would cross the whole drawing gets its own
# end dot nearby. It is the same node (__end__), drawn twice, so it takes the
# same colour. {source node: place of its end dot}
EXTRA_ENDS = {
    # Ignored emails (scope check): a dot at the top right of box 1.
    "classify_email": Rect(140, 27, 14, 14),
}

# Edges of the graph that the compact diagram leaves out: the re-check after
# a volunteer's input (back to the event details, and from the decision
# straight back to the review). The layout is final and has no room for them;
# the re-check shows as the checks running (blinking) again. The admin page's
# whole graph shows them.
HIDDEN_EDGES = {
    ("revise_draft", "extract_event_details"),
    ("check_reviewer_input", "extract_event_details"),
    ("review_knowledge", "extract_event_details"),
    ("decide", "human_review"),
    # "Save details" in the review (back to the checks, or straight to
    # decide); the layout has no room for more arrows.
    ("human_review", "extract_event_details"),
    ("human_review", "decide"),
}

# The route of every arrow: the points it passes through, from its start to
# the tip of the arrow. Arrows only run horizontally and vertically.
# An arrow between boxes starts or ends at the box itself when several of
# its nodes would need an arrow ("four checks -> Decide": one arrow from
# box 2), otherwise at the node.
# Two arrows cross once in box 1, which no layout of these nodes avoids:
# "First short reply -> Generic question" with "Process event request ->
# Checks".
ROUTES = {
    # 1 Read, and out of it.
    ("__start__", "classify_email"): [(87, 40), (87, 52)],
    ("classify_email", "__end__"): [(147, 52), (147, 41)],  # to its own end dot
    ("classify_email", "auto_response"): [(87, 80), (87, 96)],
    ("auto_response", "extract_event_details"): [(87, 124), (87, 140)],
    ("extract_event_details", "checks"): [(162, 154), (189, 154), (189, 65), (204, 65)],
    ("auto_response", "answer_general_request"): [(162, 110), (196, 110), (196, 166), (251, 166)],
    # Through the middle, into box 4.
    ("checks", "decide"): [(474, 65), (500, 65)],
    ("decide", "drafts"): [(584, 65), (610, 65)],
    ("drafts", "human_review"): [(840, 42), (1086, 42)],
    ("answer_general_request", "human_review"): [(427, 166), (858, 166), (858, 56), (1086, 56)],
    # 4 Human review, the main column, top to bottom, and back up.
    ("human_review", "check_reviewer_input"): [(1146, 62), (1146, 88)],
    ("check_reviewer_input", "human_review"): [(1176, 88), (1176, 62)],
    ("check_reviewer_input", "send_reply"): [(1161, 116), (1161, 142)],
    # Right of the column: approve (straight to sending), the calendar, the ends.
    ("human_review", "send_reply"): [(1236, 56), (1256, 56), (1256, 128), (1221, 128), (1221, 142)],
    ("human_review", "__end__"): [(1236, 48), (1436, 48), (1436, 156), (1353, 156)],
    ("send_reply", "add_to_calendar"): [(1236, 146), (1306, 146), (1306, 116)],
    ("add_to_calendar", "__end__"): [(1346, 116), (1346, 149)],
    ("send_reply", "__end__"): [(1236, 156), (1339, 156)],
    # Left of the column: the rework loop, and back up to the review.
    ("check_reviewer_input", "revise_draft"): [(1086, 96), (1046, 96)],
    ("check_reviewer_input", "review_knowledge"): [(1086, 110), (1066, 110), (1066, 149), (1046, 149)],
    ("review_knowledge", "revise_draft"): [(971, 142), (971, 116)],
    ("review_knowledge", "send_reply"): [(1046, 162), (1086, 162)],
    ("revise_draft", "human_review"): [(1031, 88), (1031, 76), (1116, 76), (1116, 62)],
    ("review_knowledge", "human_review"): [(896, 156), (882, 156), (882, 70), (1101, 70), (1101, 62)],
}


def _label(name: str, language: str) -> str:
    """A node's label for volunteers, followed by its icons: its own from
    `DIAGRAM_ICONS` if it has some, otherwise those of the tools it uses
    (`DIAGRAM_TOOLS`): "Calendar 📅"."""
    english, german = DIAGRAM_LABELS[name]
    icons = DIAGRAM_ICONS.get(name) or "".join(
        icon for icon, agents in DIAGRAM_TOOLS.values() if name in agents
    )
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
    # The second end dots (EXTRA_ENDS), for the nodes that lead to the end.
    for source, place in EXTRA_ENDS.items():
        if any(e.source == source and e.target == "__end__" for e in drawn.edges):
            nodes.append({"id": "__end__", "label": "", "shape": "end", **place.as_dict()})

    # Edges between boxes are first gathered per pair of boxes, with the real
    # nodes at each end: {(source, target, dashed): (sources, targets)}.
    gathered = {}
    for edge in drawn.edges:
        if edge.source not in NODE_PLACES or edge.target not in NODE_PLACES:
            continue  # a node that is not drawn
        if (edge.source, edge.target) in HIDDEN_EDGES:
            continue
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
