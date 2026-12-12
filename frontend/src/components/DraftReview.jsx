// The human-in-the-loop step. The graph is paused in its `human_review` node;
// the button pressed here becomes the answer that lets it continue
// (see `human_review` in backend/app/planning/nodes.py).

import { useEffect, useState } from "react";

// `locked` is set while the assistant is still working on the draft (a
// rewrite was asked for): the draft is shown, but nothing can be pressed.
export default function DraftReview({ caseData, onAnswer, busy, locked = false, t }) {
  const disabled = busy || locked;
  const [text, setText] = useState(caseData.draft); // the draft, editable
  const [feedback, setFeedback] = useState(""); // what a rewrite should change

  // When the assistant delivers a new draft (after a rewrite), show it.
  useEffect(() => {
    setText(caseData.draft);
    setFeedback("");
  }, [caseData.draft]);

  const edited = text.trim() !== caseData.draft.trim();

  function approve() {
    // An unchanged draft is approved as it is; a changed one is sent as an edit.
    onAnswer(edited ? { action: "edit", text } : { action: "approve" });
  }

  // Ask the assistant for a rewrite. Called by the button and by the Enter key.
  function revise(event) {
    event.preventDefault(); // a form would otherwise reload the page
    if (disabled || !feedback.trim()) return;
    onAnswer({ action: "revise", text: feedback });
  }

  return (
    <div className="box">
      <h3>{t("draft")}</h3>
      <p>
        {t("decision")}: <strong>{t(`decision_${caseData.decision}`)}</strong>{" "}
        <span className={caseData.uncertain ? "flag flag-uncertain" : "flag flag-ready"}>
          {caseData.uncertain ? t("uncertain") : t("ready")}
        </span>
      </p>
      <textarea
        rows={14}
        value={text}
        disabled={locked}
        onChange={(event) => setText(event.target.value)}
      />
      <p className="muted">{t(locked ? "draftLocked" : "draftHint")}</p>
      {/* The assistant's note on the last change request, e.g. that it was
          outside its job and not carried out. Written in English by the model. */}
      {caseData.review_note && !locked && (
        <p className="banner banner-warning">{caseData.review_note}</p>
      )}

      {/* After the volunteer's input changed the case, the checks ran again
          (the re-check). Their text is kept; the result is in the right column. */}
      {caseData.rechecked && !locked && <p className="banner banner-info">{t("recheckedNote")}</p>}

      {/* Facts from the volunteer's input used for this case only ("Only for
          this case" in the review of facts): a warning before sending. */}
      {caseData.unstored_facts.length > 0 && !locked && (
        <div className="banner banner-warning">
          <p>{t("unstoredTitle")}</p>
          <ul>
            {caseData.unstored_facts.map((fact) => (
              <li key={fact}>{fact}</li>
            ))}
          </ul>
          <p className="muted">{t("unstoredHint")}</p>
        </div>
      )}

      <CalendarOnSend caseData={caseData} t={t} />

      <div className="row">
        <button className="primary" disabled={disabled || !text.trim()} onClick={approve}>
          {edited ? t("approveEdited") : t("approve")}
        </button>
        <button disabled={disabled} onClick={() => onAnswer({ action: "reject" })}>
          {t("reject")}
        </button>
      </div>

      {/* A form, so that the Enter key in the text field does the same as
          the button. */}
      <form className="row" onSubmit={revise}>
        <input
          type="text"
          placeholder={t("revisePlaceholder")}
          value={feedback}
          disabled={locked}
          onChange={(event) => setFeedback(event.target.value)}
        />
        <button type="submit" disabled={disabled || !feedback.trim()}>
          {t("revise")}
        </button>
      </form>
      <p className="muted">{t("reviseHint")}</p>
    </div>
  );
}

// What sending does to the calendar, for an event not confirmed yet: with the
// decision "confirm" the event goes in; otherwise it does not, whatever the
// text says (e.g. the volunteer wrote a confirmation but a check disagrees).
function CalendarOnSend({ caseData, t }) {
  if (caseData.path !== "event" || caseData.calendar_event) return null;
  if (caseData.decision === "confirm") {
    // One calendar entry per date of the event.
    return (
      <p className="banner banner-info">
        {t("calendarOnSend")}{" "}
        {caseData.sessions.map((s) => `${s.date} · ${s.start}–${s.end}`).join(" | ")}
      </p>
    );
  }
  return <p className="muted">{t("noCalendarOnSend")}</p>;
}
