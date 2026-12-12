// The second human-in-the-loop step. The volunteer's edit or change request
// contained facts about the Kulturraum (new, temporary, or contradicting the
// documents). The graph is paused in its `review_knowledge` node until the
// volunteer has decided about each fact (see backend/app/planning/nodes.py).
//
// Per fact:  Keep     store it as it is
//            Edit     change the text or the end date, then store it
//            Only for this case   do not store it; it still holds for this case (action "discard")
// Every kept fact goes to the temporary information (left column), with or
// without an end date. The staff remove it there when it no longer holds.
// At the end: continue (the reply is sent or rewritten), or go back to the
// draft because the volunteer's own input was wrong.

import { useEffect, useState } from "react";

export default function KnowledgeReview({ caseData, onAnswer, busy, t }) {
  const notes = caseData.knowledge_notes;
  // One choice per note: { action, fact, until }. action is null until chosen.
  const [choices, setChoices] = useState([]);

  // Start with the facts as the assistant wrote them, nothing chosen yet.
  // The page fetches the case twice a second, so `notes` is a new list every
  // time; comparing its text means the choices are only reset for new notes.
  const notesKey = JSON.stringify(notes);
  useEffect(() => {
    setChoices(notes.map((note) => ({ action: null, fact: note.fact, until: note.until || "" })));
  }, [notesKey]);

  if (choices.length !== notes.length) return null; // first draw, before the effect ran

  function change(index, values) {
    setChoices(choices.map((choice, i) => (i === index ? { ...choice, ...values } : choice)));
  }

  const allDecided = choices.every((choice) => choice.action !== null);

  function send(backToDraft) {
    onAnswer({
      choices: choices.map((choice) => ({
        action: choice.action ?? "discard",
        fact: choice.fact,
        until: choice.until || null, // empty date = valid until someone removes it
      })),
      back_to_draft: backToDraft,
    });
  }

  return (
    <div className="box box-warning">
      <h3>{t("knowledgeTitle")}</h3>
      <p>{t("knowledgeIntro")}</p>

      {notes.map((note, index) => {
        const choice = choices[index];
        return (
          <div key={index} className="note">
            <div className="check-head">
              <span className={`status kind-${note.kind}`}>{t(`kind_${note.kind}`)}</span>
            </div>

            {note.kind === "conflict" && (
              <div className="banner banner-warning">
                ⚠ {t("conflictWith")} <strong>{note.source_document}</strong>: “{note.source_quote}”
                <p>{note.question}</p>
              </div>
            )}

            {choice.action === "edit" ? (
              <>
                <textarea rows={2} value={choice.fact} onChange={(e) => change(index, { fact: e.target.value })} />
                <label className="muted">
                  {t("validUntil")}{" "}
                  <input type="date" value={choice.until} onChange={(e) => change(index, { until: e.target.value })} />{" "}
                  {t("validUntilHint")}
                </label>
              </>
            ) : (
              <p>
                {choice.fact}
                {choice.until && <span className="muted"> ({t("until")} {choice.until})</span>}
              </p>
            )}

            <div className="row">
              {["keep", "edit", "discard"].map((action) => (
                <button
                  key={action}
                  className={choice.action === action ? "chip chip-active" : "chip"}
                  disabled={busy}
                  onClick={() => change(index, { action })}
                >
                  {t(`note_${action}`)}
                </button>
              ))}
            </div>
          </div>
        );
      })}

      <div className="row">
        <button className="primary" disabled={busy || !allDecided} onClick={() => send(false)}>
          {t("knowledgeContinue")}
        </button>
        <button disabled={busy} onClick={() => send(true)}>
          {t("knowledgeBack")}
        </button>
      </div>
    </div>
  );
}
