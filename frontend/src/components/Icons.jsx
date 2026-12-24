// The small icons of the buttons in the header.

// The icons are drawn in the button's text colour (currentColor), so they
// follow the colour of the link and its hover. All use the same frame:
const ICON_FRAME = {
  width: 14,
  height: 14,
  viewBox: "0 0 24 24",
  fill: "none",
  stroke: "currentColor",
  strokeWidth: 2,
  strokeLinecap: "round",
  strokeLinejoin: "round",
  "aria-hidden": true,
};

// A small crossed hammer and wrench.
export function ToolsIcon() {
  return (
    <svg {...ICON_FRAME}>
      {/* Wrench: handle from bottom left to top right, ring open at the top right */}
      <path d="M4 20 L14.5 9.5" />
      <path d="M20.45 6.39 A3.5 3.5 0 1 1 17.61 3.55" />
      {/* Hammer: handle from bottom right to top left, head across it */}
      <path d="M20 20 L8.6 8.6" />
      <path d="M11.4 5.8 L9.2 3.6 L3.6 9.2 L5.8 11.4 Z" />
    </svg>
  );
}

// A small lightbulb: the bulb, and two lines for its base.
export function LightbulbIcon() {
  return (
    <svg {...ICON_FRAME}>
      <path d="M9 18 h6" />
      <path d="M10 21 h4" />
      <path d="M9 15 c0 -2 -3 -3.5 -3 -7 a6 6 0 0 1 12 0 c0 3.5 -3 5 -3 7 Z" />
    </svg>
  );
}

// An open book, for the help pages.
export function BookIcon() {
  return (
    <svg {...ICON_FRAME}>
      <path d="M12 6 C10 4.5 6 4 3 5 V19 C6 18 10 18.5 12 20 C14 18.5 18 18 21 19 V5 C18 4 14 4.5 12 6 Z" />
      <path d="M12 6 V20" />
    </svg>
  );
}

// A gear, for the admin page: a ring with a hole and eight teeth.
export function GearIcon() {
  return (
    <svg {...ICON_FRAME}>
      <circle cx="12" cy="12" r="7" />
      <circle cx="12" cy="12" r="2.5" />
      <path d="M12 5 V2 M12 19 V22 M5 12 H2 M19 12 H22 M7 7 L5 5 M17 7 L19 5 M7 17 L5 19 M17 17 L19 19" />
    </svg>
  );
}

// An envelope, for the way back to the emails.
export function EnvelopeIcon() {
  return (
    <svg {...ICON_FRAME}>
      <rect x="2" y="4" width="20" height="16" rx="2" />
      <path d="M3 6 L12 13 L21 6" />
    </svg>
  );
}
