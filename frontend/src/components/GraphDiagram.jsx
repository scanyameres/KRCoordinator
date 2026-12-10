// Top of the middle column: the assistant's graph, with the nodes coloured
// by what they are doing for the selected case. The drawing fills the panel
// as far as it can (the bar below the panel changes its height); "Enlarge"
// shows it across the whole page. Three buttons in the title set its height:
// full (the default), small (a low strip, still readable at a glance) and
// closed (only the title).
//
// The API sends the graph as Mermaid text (a small language for diagrams).
// This component adds a few lines that colour the nodes, and lets the Mermaid
// library turn the text into a drawing (SVG).

import { useEffect, useMemo, useRef, useState } from "react";
import mermaid from "mermaid";

// The look of every drawing: Mermaid's plain "base" theme, with the font
// and greys of the rest of the page (styles.css). Nodes are white with a
// light border, stage boxes are a very light grey, arrows a soft grey.
mermaid.initialize({
  startOnLoad: false,
  theme: "base",
  themeVariables: {
    fontFamily: 'system-ui, -apple-system, "Segoe UI", sans-serif',
    fontSize: "13px",
    primaryColor: "#ffffff", // node fill
    primaryBorderColor: "#cbd2d9",
    primaryTextColor: "#1f2933",
    lineColor: "#9aa5b1", // arrows
    clusterBkg: "#f5f7fa", // stage boxes
    clusterBorder: "#e4e7eb",
    titleColor: "#52606d", // stage titles
  },
  flowchart: { wrappingWidth: 260 }, // labels stay on one line
});

let drawings = 0; // Mermaid wants a new id for every drawing

// The status colours: a light fill with a stronger border. The borders are
// the colours of the legend dots in styles.css.
const STYLES = `
	classDef running fill:#fff4d1,stroke:#f0b429,stroke-width:2px;
	classDef done fill:#e3f6ea,stroke:#7bc496;
	classDef waiting fill:#e7f5ff,stroke:#4dabf7,stroke-width:2px;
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

// The three heights of the diagram panel, chosen with the buttons in its title.
export const DIAGRAM_SIZES = ["full", "small", "closed"];

// Work out which nodes are running, done or waiting, as Mermaid "class" lines.
// `source` is the diagram's Mermaid text, to see which nodes it draws.
function colourLines(caseData, source) {
  if (!caseData) return "";

  const running = new Set(caseData.running);
  const done = new Set(caseData.done);
  const waiting = new Set();

  // The graph pauses in one of two nodes: the draft review, or the review of
  // facts found in the volunteer's input.
  if (caseData.status === "waiting_for_review") {
    waiting.add(caseData.review_type === "knowledge" ? "review_knowledge" : "human_review");
  }
  if (running.size || done.size) done.add("__start__");
  if (done.size && ["reply_sent", "event_confirmed", "handled_manually"].includes(caseData.status)) {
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

  const line = (names, style) => (names.size ? `\tclass ${[...names].join(",")} ${style};\n` : "");
  return line(running, "running") + line(done, "done") + line(waiting, "waiting");
}

// The name of the graph node that was clicked, or null. Mermaid gives each
// node box an id like "flowchart-classify_email-12"; the name is in between.
function clickedNode(event) {
  const box = event.target.closest("g.node");
  const match = box?.id.match(/flowchart-(.+)-\d+$/);
  return match ? match[1] : null;
}

// `size` is one of DIAGRAM_SIZES; App.jsx keeps it, because the column
// around the panel changes with it. `onSize` chooses another size. Without
// `onSize` (the admin page) the panel is always full size, with no size
// buttons. `title` replaces the usual title. `onNodeClick(name)`, if given,
// is called when a node is clicked (the admin page).
export default function GraphDiagram({ source, caseData, size = "full", onSize, onNodeClick, title, t }) {
  const box = useRef(null); // the page element the drawing is put into
  const [large, setLarge] = useState(false); // true: shown across the whole page

  // The full Mermaid text. It only changes when a node changes colour.
  const text = useMemo(
    () => (source ? source + STYLES + colourLines(caseData, source) : ""),
    [source, caseData],
  );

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
          <button className="link diagram-toggle" onClick={() => setLarge(!large)}>
            {t(large ? "diagramSmaller" : "diagramLarger")}
          </button>
          {!large && onSize && (
            <span className="diagram-sizes">
              {DIAGRAM_SIZES.map((option) => (
                <button
                  key={option}
                  className={option === size ? "chip chip-active" : "chip"}
                  onClick={() => onSize(option)}
                >
                  {t(`diagramSize_${option}`)}
                </button>
              ))}
            </span>
          )}
        </span>
      </div>
      {/* Kept in the page when closed (only hidden), so the drawing is not
          lost and comes back at once. */}
      <div
        className={onNodeClick ? "diagram-box diagram-clickable" : "diagram-box"}
        ref={box}
        hidden={shown === "closed"}
        onClick={(event) => {
          const name = onNodeClick && clickedNode(event);
          if (name) onNodeClick(name);
        }}
      />
    </section>
  );
}
