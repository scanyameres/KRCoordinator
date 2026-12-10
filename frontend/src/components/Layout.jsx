// Three small helpers for the layout of the page (used in App.jsx):
//
//   SplitColumn   two panels on top of each other, with a bar between them
//                 that can be dragged up or down to change their sizes
//   ResizableSide a side column with a bar at its inner edge that can be
//                 dragged left or right to change the column's width (the
//                 emails column in App.jsx, the settings in AdminPage.jsx)
//   SideToggle    the thin strip next to a side column; a click hides the
//                 column or shows it again
//
// None of them knows anything about emails or cases: they only arrange the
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

// The narrowest and widest a ResizableSide may be dragged unless it is told
// otherwise, as a share of the width of the row of columns (styles.css adds
// a smallest width in pixels).
const MIN_SIDE_SHARE = 0.12;
const MAX_SIDE_SHARE = 0.45;

// A column at the side of the page whose width can be changed: the same
// idea as SplitColumn, turned sideways. `children` is what the column shows.
// `initialShare` is the part of the page width it gets at first (0.2 = 20 %).
// The width is kept as a share, not in pixels, so it follows the window.
// `className` is the column's class in styles.css. `hidden`: the column and
// its bar are not shown (SideToggle hides the column); the chosen width is
// kept for when it is shown again.
// `side` is the side of the page the column is on: "left" (the bar is at its
// right edge) or "right" (the bar is at its left edge).
// `minShare`, `maxShare`: the narrowest and widest it may be dragged.
export function ResizableSide({
  initialShare,
  className,
  hidden,
  side = "left",
  minShare = MIN_SIDE_SHARE,
  maxShare = MAX_SIDE_SHARE,
  t,
  children,
}) {
  const [share, setShare] = useState(initialShare);
  const [dragging, setDragging] = useState(false);
  const column = useRef(null); // the page element of the column

  // As in SplitColumn: the bar captures the mouse while its button is held.
  function startDrag(event) {
    event.preventDefault(); // do not select text while dragging
    event.currentTarget.setPointerCapture(event.pointerId);
    setDragging(true);
  }

  // The column reaches from its outer edge to the mouse: from its left edge
  // for a column on the left, from its right edge for one on the right. The
  // row of columns around it (its parent) is the 100 % the share is measured
  // against.
  function drag(event) {
    if (!dragging) return;
    const row = column.current.parentElement.getBoundingClientRect();
    const box = column.current.getBoundingClientRect();
    const width = side === "left" ? event.clientX - box.left : box.right - event.clientX;
    setShare(Math.min(maxShare, Math.max(minShare, width / row.width)));
  }

  const bar = (
    <div
      className={dragging ? "splitter splitter-side splitter-active" : "splitter splitter-side"}
      title={t("dragToResize")}
      hidden={hidden}
      onPointerDown={startDrag}
      onPointerMove={drag}
      onLostPointerCapture={() => setDragging(false)} // the mouse button was released
    />
  );

  // The bar is on the inner edge: after a left column, before a right one.
  return (
    <>
      {side === "right" && bar}
      <div className={className} ref={column} hidden={hidden} style={{ flexBasis: `${share * 100}%` }}>
        {children}
      </div>
      {side === "left" && bar}
    </>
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
