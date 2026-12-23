// The show on the locked page: the diagram plays one event request from start
// to end, all in green, again and again until someone signs in. It is only a
// picture: nothing runs in the backend.
//
// For every step a light first travels along an arrow (TRAVEL_MS), then the
// step's nodes glow (`hold`, in milliseconds). With the times below one cycle
// takes 10 seconds, 3 of them at the first human review. As in the real graph,
// a rewritten draft goes back to the human review before it is sent.

import { useEffect, useState } from "react";

const TRAVEL_MS = 200; // styles.css (.edge-lit, .edge-light) uses the same time

// `arrow` is the arrow that leads to the step, "source-target" as in the data
// from the API.
const STEPS = [
  { nodes: ["__start__"], hold: 100 },
  { nodes: ["classify_email"], arrow: "__start__-classify_email", hold: 300 },
  { nodes: ["auto_response"], arrow: "classify_email-auto_response", hold: 300 },
  { nodes: ["extract_event_details"], arrow: "auto_response-extract_event_details", hold: 300 },
  {
    nodes: ["check_values", "check_calendar", "check_infrastructure", "check_past_emails"],
    arrow: "extract_event_details-checks",
    hold: 400,
  },
  { nodes: ["decide"], arrow: "checks-decide", hold: 300 },
  { nodes: ["draft_confirmation"], arrow: "decide-drafts", hold: 300 },
  { nodes: ["human_review"], arrow: "drafts-human_review", hold: 3000 },
  { nodes: ["check_reviewer_input"], arrow: "human_review-check_reviewer_input", hold: 300 },
  { nodes: ["review_knowledge"], arrow: "check_reviewer_input-review_knowledge", hold: 300 },
  { nodes: ["revise_draft"], arrow: "review_knowledge-revise_draft", hold: 300 },
  { nodes: ["human_review"], arrow: "revise_draft-human_review", hold: 250 },
  { nodes: ["send_reply"], arrow: "human_review-send_reply", hold: 300 },
  { nodes: ["add_to_calendar"], arrow: "send_reply-add_to_calendar", hold: 300 },
  { nodes: ["__end__"], arrow: "add_to_calendar-__end__", hold: 450 },
];

// The same as a flat list of moments: { step, travelling, end }, where `end`
// is when the moment is over, counted from the start of the cycle.
const MOMENTS = [];
let clock = 0;
STEPS.forEach((step, index) => {
  if (step.arrow) MOMENTS.push({ step: index, travelling: true, end: (clock += TRAVEL_MS) });
  MOMENTS.push({ step: index, travelling: false, end: (clock += step.hold) });
});
export const CYCLE_MS = clock;

// Returns null when not `active`, otherwise what CompactDrawing needs:
//   stateOf(name)  "demo-active" (glowing now), "done" or "pending"
//   litArrows      { "source-target": { travelling } }
export function useDemoFlow(active) {
  // Who prefers less movement (a setting of the computer) sees a still diagram.
  const [calm] = useState(() => window.matchMedia("(prefers-reduced-motion: reduce)").matches);
  const [moment, setMoment] = useState(0); // position in MOMENTS
  const playing = active && !calm;

  useEffect(() => {
    if (!playing) return;
    const start = performance.now();
    let timer;
    // Always worked out from the time passed since the start, so small delays
    // of the browser never add up and a cycle stays 10 seconds.
    function tick() {
      const time = (performance.now() - start) % CYCLE_MS;
      const now = MOMENTS.findIndex((entry) => time < entry.end);
      setMoment(now);
      timer = setTimeout(tick, MOMENTS[now].end - time + 1);
    }
    tick();
    return () => clearTimeout(timer); // stops when the locked page disappears
  }, [playing]);

  if (!playing) return null;

  const { step, travelling } = MOMENTS[moment];
  const finished = new Set(STEPS.slice(0, step).flatMap((entry) => entry.nodes));
  const litArrows = {};
  STEPS.slice(0, step + 1).forEach((entry, index) => {
    if (!entry.arrow) return;
    litArrows[entry.arrow] = { travelling: travelling && index === step };
  });

  return {
    stateOf(name) {
      // Active first: the human review is reached a second time.
      if (!travelling && STEPS[step].nodes.includes(name)) return "demo-active";
      return finished.has(name) ? "done" : "pending";
    },
    litArrows,
  };
}
