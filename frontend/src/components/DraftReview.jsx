// The human-in-the-loop step. The graph is paused in its `human_review` node;
// the button pressed here becomes the answer that lets it continue
// (see `human_review` in backend/app/planning/nodes.py).
//
// Buttons: Send (as it is, or the volunteer's version), Reject (handle it
// by hand) and Ask for a rewrite. When the draft confirms an event, "Send"
// is "Confirm event and send" (the event goes into the calendar after
// sending), and "Send without confirming yet" sends the text only. When the
// organiser wants to change or cancel their event, the button is "Move event
// and send", "Confirm change and send" or "Cancel event and send", and the box
// above it says what changes in the calendar.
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

  // The draft confirms a new event, a change of a confirmed one, or a
  // cancellation: sending it updates the calendar, unless "Send without
  // confirming yet".
  const confirms = caseData.cancelling || (caseData.in_planning && caseData.decision === "confirm");
  const button = confirmButton(caseData); // the text of that button; its help is the same key + "Help"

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
                {t(button)}
              </button>
              <HelpIcon text={t(`${button}Help`)} label={t("help")} />
            </span>
            <span className="with-help">
              <button disabled={disabled || !text.trim()} onClick={() => approve(false)}>
                {t(caseData.cancelling ? "sendOnlyCancel" : "sendOnly")}
              </button>
              <HelpIcon text={t(caseData.cancelling ? "sendOnlyCancelHelp" : "sendOnlyHelp")} label={t("help")} />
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

// Which text the button has that sends the draft and updates the calendar.
function confirmButton(caseData) {
  if (caseData.cancelling) return "cancelAndSend";
  if (!caseData.changing) return "confirmAndSend";
  const moves = caseData.calendar_plan.some(
    ({ entry, session }) =>
      entry && session &&
      (entry.date !== session.date || entry.start !== session.start || entry.end !== session.end),
  );
  return moves ? "moveAndSend" : "confirmChangeAndSend";
}

// What sending does to the calendar, for an event still to be confirmed: with
// the decision "confirm" the event goes in (or its entries are changed);
// otherwise nothing happens, whatever the text says (e.g. the volunteer wrote
// a confirmation but a check disagrees). The backend works out the changes,
// one per date (`calendar_plan` in nodes.py).
function CalendarOnSend({ caseData, t }) {
  if (!caseData.in_planning && !caseData.cancelling) return null;
  if (!caseData.cancelling && caseData.decision !== "confirm") {
    return <p className="muted">{t(caseData.changing ? "noChangeOnSend" : "noCalendarOnSend")}</p>;
  }
  const changes = caseData.calendar_plan.filter((item) => item.action !== "keep");
  if (changes.length === 0) {
    return <p className="banner banner-info">{t(caseData.cancelling ? "calendarNothing" : "calendarStays")}</p>;
  }
  return (
    <div className="banner banner-info">
      {t(caseData.changing || caseData.cancelling ? "calendarChangeOnSend" : "calendarOnSend")}
      {changes.map((item, index) => (
        <div key={index}>
          {(caseData.changing || caseData.cancelling) && <strong>{t(`plan_${item.action}`)}: </strong>}
          {item.entry && whenText(item.entry, item.entry.title)}
          {item.entry && item.session && " → "}
          {item.session && whenText(item.session, item.title)}
        </div>
      ))}
    </div>
  );
}

// One date as text, e.g. "2027-02-18 · 19:00–21:00 · Seed swap evening".
function whenText(time, title) {
  return `${time.date} · ${time.start}–${time.end} · ${title}`;
}
