// Top of the middle column: the assistant's graph, with the nodes coloured
// by what they are doing for the selected case. The drawing fills the width
// of the column; "Enlarge" shows it across the whole page.
//
// The API sends the graph as Mermaid text (a small language for diagrams).
// This component adds a few lines that colour the nodes, and lets the Mermaid
// library turn the text into a drawing (SVG).

import { useEffect, useMemo, useRef, useState } from "react";
import mermaid from "mermaid";

mermaid.initialize({ startOnLoad: false, theme: "neutral" });

let drawings = 0; // Mermaid wants a new id for every drawing

// The colours. The same ones are used for the legend in styles.css.
const STYLES = `
	classDef running fill:#ffd166,stroke:#b7791f,stroke-width:2px;
	classDef done fill:#b7e4c7,stroke:#2d6a4f;
	classDef waiting fill:#a5d8ff,stroke:#1c7ed6,stroke-width:2px;
`;

// The tools are not nodes of the graph: they are used inside these agent nodes.
const TOOL_USERS = {
  get_calendar: ["check_calendar", "answer_general_request", "revise_draft"],
  change_calendar: ["revise_draft"],
  read_document: ["answer_general_request"],
};

// Work out which nodes are running, done or waiting, as Mermaid "class" lines.
function colourLines(caseData) {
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
  // A tool is shown as running while a node that uses it is running.
  for (const tool of caseData.tools_used) {
    const inUse = (TOOL_USERS[tool] || []).some((node) => running.has(node));
    (inUse ? running : done).add(tool);
  }
  // A node that runs again (or waits) is no longer shown as done.
  for (const name of [...running, ...waiting]) done.delete(name);

  const line = (names, style) => (names.size ? `\tclass ${[...names].join(",")} ${style};\n` : "");
  return line(running, "running") + line(done, "done") + line(waiting, "waiting");
}

export default function GraphDiagram({ source, caseData, t }) {
  const box = useRef(null); // the page element the drawing is put into
  const [large, setLarge] = useState(false); // true: shown across the whole page

  // The full Mermaid text. It only changes when a node changes colour.
  const text = useMemo(
    () => (source ? source + STYLES + colourLines(caseData) : ""),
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

  return (
    <section className={large ? "panel diagram diagram-large" : "panel diagram"}>
      <div className="diagram-head">
        <h2>{t("diagram")}</h2>
        <span className="legend">
          <i className="dot dot-running" /> {t("legendRunning")}
          <i className="dot dot-done" /> {t("legendDone")}
          <i className="dot dot-waiting" /> {t("legendWaiting")}
          <button className="link diagram-toggle" onClick={() => setLarge(!large)}>
            {t(large ? "diagramSmaller" : "diagramLarger")}
          </button>
        </span>
      </div>
      <div className="diagram-box" ref={box} />
    </section>
  );
}
