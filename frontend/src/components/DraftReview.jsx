// The human-in-the-loop step. The graph is paused in its `human_review` node;
// the button pressed here becomes the answer that lets it continue
// (see `human_review` in backend/app/planning/nodes.py).
//
// Buttons: Send (as it is, or the volunteer's version), Reject (handle it
// by hand) and Ask for a rewrite. When the draft confirms an event, "Send"
// is "Confirm event and send" (the event goes into the calendar after
// sending), and "Send without confirming yet" sends the text only.
// Each button has a (?) next to it that explains it. To override the
// assistant's doubts, staff use "Edit details" in the right column.

import { useEffect, useState } from "react";
import HelpIcon from "./HelpIcon.jsx";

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

  // The draft confirms an event that is not in the calendar yet: sending it
  // puts the event into the calendar, unless "Send without confirming yet".
  const confirms = caseData.path === "event" && caseData.decision === "confirm" && !caseData.calendar_event;

  // An unchanged draft is approved as it is; a changed one is sent as an edit.
  // `confirm` false: the event stays out of the calendar.
  function approve(confirm = true) {
    onAnswer(edited ? { action: "edit", text, confirm } : { action: "approve", confirm });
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

      {/* Dates in the draft that are already over (e.g. a wrong year).
          Worked out by the backend (`past_dates_in`); only a warning. */}
      {caseData.draft_past_dates.length > 0 && !locked && (
        <p className="banner banner-error">
          {t("draftPastDates")} {caseData.draft_past_dates.join(", ")}
        </p>
      )}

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
        {confirms ? (
          <>
            <span className="with-help">
              <button className="confirm" disabled={disabled || !text.trim()} onClick={() => approve(true)}>
                {t("confirmAndSend")}
              </button>
              <HelpIcon text={t("confirmAndSendHelp")} label={t("help")} />
            </span>
            <span className="with-help">
              <button disabled={disabled || !text.trim()} onClick={() => approve(false)}>
                {t("sendOnly")}
              </button>
              <HelpIcon text={t("sendOnlyHelp")} label={t("help")} />
            </span>
          </>
        ) : (
          <span className="with-help">
            <button className="primary" disabled={disabled || !text.trim()} onClick={() => approve(true)}>
              {edited ? t("approveEdited") : t("approve")}
            </button>
            <HelpIcon text={t(edited ? "approveEditedHelp" : "approveHelp")} label={t("help")} />
          </span>
        )}
        <span className="with-help">
          <button disabled={disabled} onClick={() => onAnswer({ action: "reject" })}>
            {t("reject")}
          </button>
          <HelpIcon text={t("rejectHelp")} label={t("help")} />
        </span>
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
        <HelpIcon text={t("reviseHelp")} label={t("help")} />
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
