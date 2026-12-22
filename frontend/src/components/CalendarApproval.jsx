// The third human-in-the-loop step. While rewriting a draft, the assistant
// wants to change the calendar (because the volunteer's change request asked
// for it, e.g. "the Sprachcafé on the 21st is cancelled, delete it"). Nothing
// is changed yet: the graph is paused inside `revise_draft` until the
// volunteer approves or rejects each proposed change. This pause comes from
// HumanInTheLoopMiddleware (see backend/app/planning/nodes.py).
//
// Per change:  Approve   the change is made
//              Reject    it is not made; an optional reason is passed to the
//                        assistant, which then finishes the draft
// The answer lists one decision per change, in the order shown.

import { useEffect, useState } from "react";

export default function CalendarApproval({ caseData, onAnswer, busy, t }) {
  const requests = caseData.calendar_requests;
  // One choice per change: { type: "approve" | "reject" | null, message }.
  const [choices, setChoices] = useState([]);

  // The page fetches the case twice a second; reset only for new requests.
  const requestsKey = JSON.stringify(requests);
  useEffect(() => {
    setChoices(requests.map(() => ({ type: null, message: "" })));
  }, [requestsKey]);

  if (choices.length !== requests.length) return null; // first draw, before the effect ran

  function change(index, values) {
    setChoices(choices.map((choice, i) => (i === index ? { ...choice, ...values } : choice)));
  }

  const allDecided = choices.every((choice) => choice.type !== null);

  return (
    <div className="box box-warning">
      <h3>{t("calendarApprovalTitle")}</h3>
      <p>{t("calendarApprovalIntro")}</p>
      {requests.length > caseData.calendar_limit && (
        <p className="banner banner-warning">{t("calendarApprovalLimit").replace("{n}", caseData.calendar_limit)}</p>
      )}

      {requests.map((request, index) => {
        const choice = choices[index];
        return (
          <div key={index} className="note">
            <p>
              <strong>{t(`calendarAction_${request.action}`)}</strong> {describe(request, t)}
            </p>
            <div className="row">
              {["approve", "reject"].map((type) => (
                <button
                  key={type}
                  className={choice.type === type ? "chip chip-active" : "chip"}
                  disabled={busy}
                  onClick={() => change(index, { type })}
                >
                  {t(`calendar_${type}`)}
                </button>
              ))}
            </div>
            {choice.type === "reject" && (
              <input
                type="text"
                placeholder={t("calendarRejectReason")}
                value={choice.message}
                onChange={(e) => change(index, { message: e.target.value })}
              />
            )}
          </div>
        );
      })}

      <div className="row">
        <button className="primary" disabled={busy || !allDecided} onClick={() => onAnswer({ decisions: choices })}>
          {t("knowledgeContinue")}
        </button>
      </div>
    </div>
  );
}

// "2027-01-21 18:00–20:00 Sprachcafé", or old → new for a change.
function describe(request, t) {
  const text = (event) => [event.date, event.start && `${event.start}–${event.end ?? ""}`, event.title].filter(Boolean).join(" ");
  if (request.unknown_event) return t("calendarUnknownEvent");
  if (request.action === "add") return text(request.changes);
  if (request.action === "delete") return text(request.event);
  return `${text(request.event)} → ${text({ ...request.event, ...request.changes })}`;
}
