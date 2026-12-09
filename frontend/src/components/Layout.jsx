// Two small helpers for the layout of the page (used in App.jsx):
//
//   SplitColumn  two panels on top of each other, with a bar between them
//                that can be dragged up or down to change their sizes
//   SideToggle   the thin strip next to a side column; a click hides the
//                column or shows it again
//
// Neither knows anything about emails or cases: they only arrange the
// panels they are given.

import { useRef, useState } from "react";

// `children` are the two panels: the first one goes on top.
// `initialShare` is the part of the height the top panel gets at first
// (0.65 = 65 %). The sizes are kept as shares, not pixels, so they follow
// the window when it changes size.
// `fixedTop`: the top panel sets its own height (e.g. the diagram made
// small or closed); the bar is hidden and the bottom panel gets the rest.
export function SplitColumn({ initialShare, fixedTop = false, t, children }) {
  const [top, bottom] = children;
  const [share, setShare] = useState(initialShare);
  const [dragging, setDragging] = useState(false);
  const column = useRef(null); // the page element, to measure its height

  // While the mouse button is held on the bar, the bar "captures" the mouse:
  // it keeps receiving its movements even when the mouse leaves the bar.
  function startDrag(event) {
    event.preventDefault(); // do not select text while dragging
    event.currentTarget.setPointerCapture(event.pointerId);
    setDragging(true);
  }

  function drag(event) {
    if (!dragging) return;
    const box = column.current.getBoundingClientRect();
    const position = (event.clientY - box.top) / box.height;
    setShare(Math.min(0.9, Math.max(0.1, position))); // each panel keeps at least 10 %
  }

  // With a fixed top, the bar is only an empty gap that cannot be dragged.
  let barClass = dragging ? "splitter splitter-active" : "splitter";
  if (fixedTop) barClass = "split-gap";

  return (
    <div className="split" ref={column}>
      {/* The two parts grow in the ratio share : (1 - share). */}
      <div
        className={fixedTop ? "split-part split-part-fixed" : "split-part"}
        style={{ flexGrow: fixedTop ? 0 : share }}
      >
        {top}
      </div>
      <div
        className={barClass}
        title={fixedTop ? undefined : t("dragToResize")}
        onPointerDown={fixedTop ? undefined : startDrag}
        onPointerMove={drag}
        onLostPointerCapture={() => setDragging(false)} // the mouse button was released
      />
      <div className="split-part" style={{ flexGrow: fixedTop ? 1 : 1 - share }}>
        {bottom}
      </div>
    </div>
  );
}

// `side` is "left" or "right": the side of the page the column is on.
// The arrow points the way the column will move: towards the edge to hide
// it, away from the edge to show it again. A hidden column leaves a narrow
// strip with its name, so it is easy to find again.
export function SideToggle({ side, open, onToggle, label, t }) {
  const pointsLeft = (side === "left") === open;
  return (
    <button
      className={open ? "side-toggle" : "side-toggle side-toggle-closed"}
      title={`${t(open ? "hide" : "show")}: ${label}`}
      onClick={onToggle}
    >
      <span>{pointsLeft ? "‹" : "›"}</span>
      {!open && <span className="side-toggle-label">{label}</span>}
    </button>
  );
}
