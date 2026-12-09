// The human-in-the-loop step. The graph is paused in its `human_review` node;
// the button pressed here becomes the answer that lets it continue
// (see `human_review` in backend/app/planning/nodes.py).

import { useEffect, useState } from "react";

export default function DraftReview({ caseData, onAnswer, busy, t }) {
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

  return (
    <div className="box">
      <h3>{t("draft")}</h3>
      <p>
        {t("decision")}: <strong>{t(`decision_${caseData.decision}`)}</strong>{" "}
        <span className={caseData.uncertain ? "flag flag-uncertain" : "flag flag-ready"}>
          {caseData.uncertain ? t("uncertain") : t("ready")}
        </span>
      </p>
      <textarea rows={14} value={text} onChange={(event) => setText(event.target.value)} />
      <p className="muted">{t("draftHint")}</p>

      <div className="row">
        <button className="primary" disabled={busy || !text.trim()} onClick={approve}>
          {edited ? t("approveEdited") : t("approve")}
        </button>
        <button disabled={busy} onClick={() => onAnswer({ action: "reject" })}>
          {t("reject")}
        </button>
      </div>

      <div className="row">
        <input
          type="text"
          placeholder={t("revisePlaceholder")}
          value={feedback}
          onChange={(event) => setFeedback(event.target.value)}
        />
        <button
          disabled={busy || !feedback.trim()}
          onClick={() => onAnswer({ action: "revise", text: feedback })}
        >
          {t("revise")}
        </button>
      </div>
    </div>
  );
}
