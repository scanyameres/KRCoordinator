// The compact diagram of the main page, drawn as SVG (a picture made of
// shapes) from the data the API sends: stage boxes, nodes and arrows, each
// at a fixed place. Where things go is decided in the backend
// (backend/app/planning/diagram.py, compact_diagram); this component only
// draws them, in this order: boxes, then arrows, then nodes on top.
//
// Each node is a group <g class="node STATE" data-node="NAME">. The class
// gives it its colour (styles.css, "compact diagram"), and GraphDiagram.jsx
// finds the node under the mouse by its data-node.

import { useLayoutEffect, useRef } from "react";

// The text inside a stage box or a node keeps this far from its sides.
const TEXT_MARGIN = 8;

// The three drafts (box 3) show what they wrote once they are done: a tick
// for a confirmation, a question mark for questions, a cross for a decline.
// {node: [sign, class]}; the colours are in styles.css ("compact diagram").
const RESULT_SIGNS = {
  draft_confirmation: ["✓", "sign-yes"],
  draft_questions: ["?", "sign-ask"],
  draft_decline: ["✗", "sign-no"],
};

// `layout`: { width, height, boxes, nodes, edges } from the API.
// `stateOf(name)`: "running", "done", "waiting", "skipped" or "pending".
// `marks`: { node name: a short green text shown on the node's lower edge }.
// `litArrows`: arrows lit green by the show on the locked page (demoFlow.js).
export default function CompactDrawing({ layout, stateOf, marks = {}, litArrows = {} }) {
  const drawing = useRef(null);

  // A text wider than its box (e.g. a long German word) is squeezed to fit.
  // The width of a text is only known once the browser has drawn it, so
  // this runs just after drawing, before the page is shown.
  useLayoutEffect(() => {
    for (const text of drawing.current.querySelectorAll("text[data-room]")) {
      text.removeAttribute("textLength");
      const room = Number(text.dataset.room);
      if (text.getComputedTextLength() > room) {
        text.setAttribute("textLength", room);
        text.setAttribute("lengthAdjust", "spacingAndGlyphs");
      }
    }
  }, [layout]);

  const { width, height, boxes, nodes, edges } = layout;
  return (
    <svg
      ref={drawing}
      className="compact-drawing"
      viewBox={`-4 -4 ${width + 8} ${height + 8}`}
    >
      {/* The arrow head, put at the end of every arrow (markerEnd). */}
      <defs>
        <marker
          id="compact-arrow"
          viewBox="0 0 10 10"
          refX="10"
          refY="5"
          markerWidth="7"
          markerHeight="7"
          orient="auto"
        >
          <path d="M 0 0 L 10 5 L 0 10 z" className="arrow-head" />
        </marker>
      </defs>

      {boxes.map((box) => (
        <g key={box.id} className="stage">
          <rect x={box.x} y={box.y} width={box.w} height={box.h} rx="8" />
          <text x={box.x + box.w / 2} y={box.y + 16} data-room={box.w - 2 * TEXT_MARGIN}>
            {box.title}
          </text>
        </g>
      ))}

      {edges.map((edge) => (
        <polyline
          key={`${edge.source}-${edge.target}`}
          className={edge.dashed ? "edge edge-dashed" : "edge"}
          points={edge.points.map(([x, y]) => `${x},${y}`).join(" ")}
          markerEnd="url(#compact-arrow)"
        />
      ))}

      {/* Lit arrows, drawn over the normal ones: a green line that grows from
          its start to its end and, while it does, a bright light at its tip.
          pathLength="1" lets styles.css treat every arrow as 1 long. */}
      {edges.map((edge) => {
        const key = `${edge.source}-${edge.target}`;
        const lit = litArrows[key];
        if (!lit) return null;
        const points = edge.points.map(([x, y]) => `${x},${y}`).join(" ");
        return (
          <g key={key}>
            <polyline className="edge-lit" points={points} pathLength="1" />
            {lit.travelling && <polyline className="edge-light" points={points} pathLength="1" />}
          </g>
        );
      })}

      {nodes.map((node) => (
        // The key includes the place: the end dot can be drawn twice.
        <g key={`${node.id}-${node.x}-${node.y}`} className={`node ${stateOf(node.id)}`} data-node={node.id}>
          {node.shape === "box" ? (
            <>
              <rect x={node.x} y={node.y} width={node.w} height={node.h} rx="7" />
              <text
                x={node.x + node.w / 2}
                y={node.y + node.h / 2}
                data-room={node.w - 2 * TEXT_MARGIN}
              >
                {node.label}
                {RESULT_SIGNS[node.id] && stateOf(node.id) === "done" && (
                  <tspan className={`sign ${RESULT_SIGNS[node.id][1]}`}>
                    {" "}
                    {RESULT_SIGNS[node.id][0]}
                  </tspan>
                )}
              </text>
              {marks[node.id] && (
                <text className="mark" x={node.x + node.w - 6} y={node.y + node.h}>
                  {marks[node.id]}
                </text>
              )}
            </>
          ) : (
            // Start and end: a small circle; the end has a second ring.
            <>
              <circle cx={node.x + node.w / 2} cy={node.y + node.h / 2} r={node.w / 2} />
              {node.shape === "end" && (
                <circle
                  className="end-ring"
                  cx={node.x + node.w / 2}
                  cy={node.y + node.h / 2}
                  r={node.w / 2 - 3}
                />
              )}
            </>
          )}
        </g>
      ))}
    </svg>
  );
}
