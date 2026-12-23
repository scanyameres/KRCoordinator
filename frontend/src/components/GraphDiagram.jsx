// Top of the middle column: the assistant's graph, with the nodes coloured
// by what they are doing for the selected case. Three buttons in the title:
// "Hide" (only the title), "Small" (a low strip, still readable at a glance;
// the default) and "Enlarge" (across the whole page, with a "✕ Close" button).
// On the admin page the drawing fills the panel instead.
//
// Two kinds of drawing:
// - main page: the API sends the compact diagram as data (boxes, nodes and
//   arrows at fixed places), drawn by CompactDrawing.jsx (`layout` prop);
// - admin page: the API sends the whole graph as Mermaid text (a small
//   language for diagrams). This component adds a few lines that colour the
//   nodes, and lets the Mermaid library turn the text into a drawing (SVG)
//   (`source` prop).

import { useEffect, useMemo, useRef, useState } from "react";
import mermaid from "mermaid";
import CompactDrawing from "./CompactDrawing.jsx";
import { useDemoFlow } from "./demoFlow.js";

// The look of the Mermaid drawing (admin page): Mermaid's plain "base" theme, with the font
// and greens of the rest of the page. Nodes are white with a light green
// border, stage boxes are a very light green, arrows a soft green.
// Mermaid needs the colour values themselves, so they are repeated here:
// each comment names the variable in styles.css (":root") it must match.
mermaid.initialize({
  startOnLoad: false,
  theme: "base",
  themeVariables: {
    fontFamily: 'system-ui, -apple-system, "Segoe UI", sans-serif',
    fontSize: "13px",
    primaryColor: "#ffffff", // node fill (--surface)
    primaryBorderColor: "#9dbb9c", // (--green-line)
    primaryTextColor: "#16240f", // (--text)
    lineColor: "#7d9a7c", // arrows: a little darker than --green-line
    clusterBkg: "#eff7ed", // stage boxes (--green-page-soft)
    clusterBorder: "#c8dec8", // (--green-border)
    titleColor: "#365c34", // stage titles (--green-deep)
  },
  flowchart: { wrappingWidth: 260 }, // labels stay on one line
});

let drawings = 0; // Mermaid wants a new id for every drawing

// The status colours of the Mermaid drawing: a fill with a stronger border.
// The compact drawing takes the same colours from styles.css. The borders are the
// colours of the legend dots in styles.css (.dot-running, .dot-done,
// .dot-waiting, .dot-skipped), which use these variables; keep both in sync:
//   running  amber  fill --warn-soft,  border --warn
//   done     green  fill --ok-strong,  border --green-dark (clearly darker
//                   than the stage boxes behind the nodes)
//   waiting  red    fill --error-bg,   border --error: a volunteer has to act
//   flagged  orange fill --action-soft, border --action: a check that is done
//                   but found a problem or missing information
//   skipped  grey   fill --skipped-bg, border --skipped: not needed for this email
const STYLES = `
	classDef running fill:#fbf2d3,stroke:#d39a1c,stroke-width:2px;
	classDef done fill:#b9dca9,stroke:#4a7a48,stroke-width:1.5px;
	classDef waiting fill:#f3cdc5,stroke:#c2503f,stroke-width:2.5px;
	classDef flagged fill:#fde6cf,stroke:#e8892b,stroke-width:2px;
	classDef skipped fill:#f2f4f2,stroke:#c9d0ca,color:#98a29b;
`;

// The tools are not nodes of the graph: they are used inside agent nodes.
// Only the detailed diagram (admin page) draws them as boxes; the compact
// one shows their icon in the agent's label. {tool name: agents using it}
// The same list as DIAGRAM_TOOLS in backend/app/planning/graph.py.
const TOOL_NODES = {
  get_calendar: ["check_calendar", "answer_general_request", "revise_draft"],
  read_document: ["answer_general_request"],
  change_calendar: ["revise_draft"],
  search_past_emails: ["check_past_emails", "answer_general_request"],
};

// The two heights of the diagram panel in the column, chosen with the buttons
// in its title ("Enlarge" is a third button, see below). A "full" size, the
// drawing filling the panel, is only used on the admin page.
export const DIAGRAM_SIZES = ["closed", "small"];

// The checks whose node turns orange ("flagged") when their result is not
// "ok" (a problem, or missing information), or leaves a point to staff (its
// notes then start with "Staff to decide", e.g. too many people). The past-emails check stays green:
// what it finds informs the draft but does not decide the request.
const FLAGGED_CHECKS = {
  check_values: "values",
  check_calendar: "calendar",
  check_infrastructure: "infrastructure",
};

// Work out the state of the nodes for the selected case: five sets of node
// names. A node in none of them has not been reached yet.
// `source` is the diagram's Mermaid text, to see which nodes it draws
// (empty for the compact drawing, which draws no tools).
function nodeStates(caseData, source = "") {
  const running = new Set(caseData.running);
  const done = new Set(caseData.done);
  const waiting = new Set();
  // Nodes this email will not need, e.g. the event checks for a general
  // question. The API works them out once the email is sorted.
  const skipped = new Set(caseData.not_applicable);

  // The graph pauses in one of three nodes: the draft review, the review of
  // facts found in the volunteer's input, or the rewrite (calendar changes
  // waiting for approval).
  const pausedIn = { knowledge: "review_knowledge", calendar: "revise_draft" };
  if (caseData.status === "waiting_for_review") {
    waiting.add(pausedIn[caseData.review_type] ?? "human_review");
  }
  if (running.size || done.size) done.add("__start__");
  if (done.size && ["reply_sent", "event_confirmed", "event_cancelled", "handled_manually", "ignored"].includes(caseData.status)) {
    done.add("__end__");
  }
  // A used tool is shown as running while an agent next to it is running,
  // and as done once such an agent is done. Only tools drawn as a box count
  // (the detailed diagram draws them as get_calendar[[...]]).
  for (const [tool, agents] of Object.entries(TOOL_NODES)) {
    if (!source.includes(`${tool}[[`) || !caseData.tools_used.includes(tool)) continue;
    if (agents.some((agent) => running.has(agent))) running.add(tool);
    else if (agents.some((agent) => done.has(agent))) done.add(tool);
  }
  // A node that runs again (or waits) is no longer shown as done.
  for (const name of [...running, ...waiting]) done.delete(name);
  // A finished check that did not end with "ok": orange instead of green.
  const flagged = new Set();
  for (const [node, check] of Object.entries(FLAGGED_CHECKS)) {
    const result = caseData.checks?.[check];
    if (done.has(node) && result && !result.skipped && (result.status !== "ok" || /^\s*staff to decide/i.test(result.notes))) {
      done.delete(node);
      flagged.add(node);
    }
  }
  for (const name of [...running, ...waiting, ...done, ...flagged]) skipped.delete(name);
  return { running, done, waiting, flagged, skipped };
}

// The state of one node as a word: the name of its set, or "pending".
function stateOf(name, states) {
  return Object.keys(states).find((state) => states[state].has(name)) ?? "pending";
}

// The node states as Mermaid "class" lines, which colour the nodes.
function colourLines(caseData, source) {
  if (!caseData) return "";
  return Object.entries(nodeStates(caseData, source))
    .map(([state, names]) => (names.size ? `\tclass ${[...names].join(",")} ${state};\n` : ""))
    .join("");
}

// The name of the graph node that was clicked, or null. The compact drawing
// names it in data-node; Mermaid gives each node box an id like
// "flowchart-classify_email-12", with the name in between.
function clickedNode(event) {
  const box = event.target.closest("g.node");
  if (box?.dataset.node) return box.dataset.node;
  const match = box?.id.match(/flowchart-(.+)-\d+$/);
  return match ? match[1] : null;
}

// Either `layout` (the compact drawing's data) or `source` (Mermaid text) is
// given. `size` is one of DIAGRAM_SIZES; App.jsx keeps it, because the column
// around the panel changes with it. `onSize` chooses another size. Without
// `onSize` (the admin page) the panel is always full size, with no size
// buttons. `title` replaces the usual title. `onNodeClick(name)`, if given,
// is called when a node is clicked (the admin page). `descriptions`
// ({node: what it does}) are shown in a small box while the mouse is over a
// node, with the node's state and result for the selected case. `locked` (the
// page before signing in) leaves out the "Enlarge" button and plays a show of
// one event request in the compact drawing (demoFlow.js).
export default function GraphDiagram({
  layout,
  source,
  descriptions = {},
  caseData,
  size = "full",
  onSize,
  onNodeClick,
  title,
  locked = false,
  t,
}) {
  const box = useRef(null); // the page element the drawing is put into
  const [large, setLarge] = useState(false); // true: shown across the whole page
  // The node under the mouse: { name, x, y } (where its box goes), or null.
  const [tip, setTip] = useState(null);

  // The full Mermaid text. It only changes when a node changes colour.
  const text = useMemo(
    () => (source ? source + STYLES + colourLines(caseData, source) : ""),
    [source, caseData],
  );

  // The state of every node for the selected case, for the compact drawing.
  const states = useMemo(() => (caseData ? nodeStates(caseData, source) : null), [caseData, source]);
  const demo = useDemoFlow(locked); // null unless the locked page plays its show
  const stateFor = demo?.stateOf ?? ((name) => (states ? stateOf(name, states) : "pending"));

  // Show the explanation of the node under the mouse, at once (the browser's
  // own tooltips only appear after a second). The box sits just below the
  // node, and stays inside the window near its left and right edge.
  function showTip(event) {
    const node = event.target.closest("g.node");
    const name = clickedNode(event);
    if (!name || !descriptions[name]) return setTip(null);
    if (tip?.name === name) return; // still the same node: nothing changes
    const place = node.getBoundingClientRect();
    const x = Math.min(Math.max(place.left + place.width / 2, 180), window.innerWidth - 180);
    setTip({ name, x, y: place.bottom + 6 });
  }

  // What the box says about the selected case: the node's state, and what
  // the node found ("results" in the API's answer) once it is done.
  const tipState = tip && caseData ? stateOf(tip.name, nodeStates(caseData, source)) : null;
  const tipResult = ["done", "flagged"].includes(tipState) ? caseData.results?.[tip.name] : null;

  // Draw again whenever the text has changed.
  useEffect(() => {
    if (!text) return;
    let cancelled = false;
    drawings += 1;
    mermaid.render(`graph-${drawings}`, text).then(({ svg }) => {
      if (!cancelled && box.current) box.current.innerHTML = svg;
    });
    return () => {
      cancelled = true;
    };
  }, [text]);

  // "Enlarge" always shows the whole drawing, whatever the size in the column.
  const shown = large ? "full" : size;

  return (
    <section className={`panel diagram diagram-${shown}${large ? " diagram-large" : ""}`}>
      <div className="diagram-head">
        <h2>{title ?? t("diagram")}</h2>
        <span className="legend">
          <i className="dot dot-running" /> {t("legendRunning")}
          <i className="dot dot-done" /> {t("legendDone")}
          <i className="dot dot-waiting" /> {t("legendWaiting")}
          <i className="dot dot-flagged" /> {t("legendFlagged")}
          <i className="dot dot-skipped" /> {t("legendSkipped")}
          {/* "Hide" and "Small", then "Enlarge", all in the same look. When
              enlarged, only "✕ Close" is left. */}
          <span className="diagram-sizes">
            {!large &&
              onSize &&
              DIAGRAM_SIZES.map((option) => (
                <button
                  key={option}
                  className={option === size ? "chip chip-active" : "chip"}
                  onClick={() => onSize(option)}
                >
                  {t(`diagramSize_${option}`)}
                </button>
              ))}
            {!locked && (
              <button className={large ? "chip chip-close" : "chip"} onClick={() => setLarge(!large)}>
                {t(large ? "diagramSmaller" : "diagramLarger")}
              </button>
            )}
          </span>
        </span>
      </div>
      {/* Kept in the page when closed (only hidden), so the drawing is not
          lost and comes back at once. */}
      <div
        className={onNodeClick ? "diagram-box diagram-clickable" : "diagram-box"}
        ref={layout ? null : box}
        hidden={shown === "closed"}
        onClick={(event) => {
          const name = onNodeClick && clickedNode(event);
          if (name) onNodeClick(name);
        }}
        onMouseMove={showTip}
        onMouseLeave={() => setTip(null)}
      >
        {/* The compact drawing is drawn by React; Mermaid's drawing is put
            into this element by the effect above. */}
        {layout && (
          <CompactDrawing
            layout={layout}
            stateOf={stateFor}
            litArrows={demo?.litArrows}
            // A green "Sent" under the first short reply, once it has gone out.
            marks={caseData?.acknowledgement_sent ? { auto_response: `✓ ${t("sentMark")}` } : {}}
          />
        )}
      </div>
      {tip && (
        <div className="diagram-tip" style={{ left: tip.x, top: tip.y }}>
          {descriptions[tip.name]}
          {tipState && <span className={`tip-state tip-${tipState}`}>{t(`nodeState_${tipState}`)}</span>}
          {tipResult && (
            <div className="tip-result">
              {t("nodeResult")} {tipResult}
            </div>
          )}
        </div>
      )}
    </section>
  );
}
