// A small round (?) button that explains the button or field next to it.
//   - the mouse over it (or the Tab key reaching it) shows the text at once
//     in a small dark box;
//   - a click keeps the box open until the next click (for touch screens,
//     where there is no mouse to hover with).
// Same look as the explanations on the admin page (CSS: button.help, .help-tip).
//
// Usage:  <HelpIcon text={t("confirmEventHelp")} label={t("help")} />

import { useEffect, useState } from "react";

const TIP_WIDTH = 280; // px, the widest the box gets

export default function HelpIcon({ text, label = "?" }) {
  const [tip, setTip] = useState(null); // where the box goes on the screen, or null
  const [pinned, setPinned] = useState(false); // opened by a click

  // The box is placed on the screen (CSS `position: fixed`), so the edges of
  // a panel cannot cut it off: below the button, or above it when there is
  // little room below, and moved left when it would leave the window.
  function place(button) {
    const rect = button.getBoundingClientRect();
    const width = Math.min(TIP_WIDTH, window.innerWidth - 16);
    const left = Math.max(8, Math.min(rect.left, window.innerWidth - width - 8));
    const roomBelow = window.innerHeight - rect.bottom;
    return roomBelow > 160
      ? { left, width, top: rect.bottom + 6 }
      : { left, width, bottom: window.innerHeight - rect.top + 6 };
  }

  // While the box is shown, hide it when anything scrolls: the button moves
  // away from under it. (`true`: also scrolling inside a panel.)
  useEffect(() => {
    if (!tip) return;
    const hide = () => {
      setTip(null);
      setPinned(false);
    };
    window.addEventListener("scroll", hide, true);
    return () => window.removeEventListener("scroll", hide, true);
  }, [tip]);

  const show = (event) => setTip(place(event.currentTarget));
  const hide = () => !pinned && setTip(null);

  return (
    <>
      <button
        type="button" // inside a form it must not submit it
        className={pinned ? "help help-open" : "help"}
        aria-label={label}
        onMouseEnter={show}
        onMouseLeave={hide}
        onFocus={show}
        onBlur={() => {
          setPinned(false);
          setTip(null);
        }}
        onClick={(event) => {
          setPinned(!pinned);
          setTip(pinned ? null : place(event.currentTarget));
        }}
      >
        ?
      </button>
      {tip && (
        <span className="help-tip" role="tooltip" style={tip}>
          {text}
        </span>
      )}
    </>
  );
}
