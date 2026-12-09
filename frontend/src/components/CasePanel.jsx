// Middle column: the conversation, and below it whatever the volunteer can
// do next. What is shown depends on the status of the case:
//
//   new                 the email, and whether it belongs to an open case
//                       (RelatedCase: add it there, or start a new case)
//   running             a note that the assistant is working. During a
//                       rewrite the old draft stays visible, but locked
//   waiting_for_review  the draft with approve / rewrite / reject (DraftReview),
//                       or the facts found in the volunteer's input (KnowledgeReview)
//   reply_sent,
//   event_confirmed,
//   handled_manually    a box to type in the organiser's answer
//   error               the error and a retry button

import { useState } from "react";
import DraftReview from "./DraftReview.jsx";
import KnowledgeReview from "./KnowledgeReview.jsx";
import RelatedCase from "./RelatedCase.jsx";

export default function CasePanel({ email, caseData, actions, busy, actionError, t }) {
  if (!email || !caseData) {
    return (
      <section className="panel">
        <p className="muted">{t("selectEmail")}</p>
      </section>
    );
  }

  const status = caseData.status;
  const reviewingDraft = status === "waiting_for_review" && caseData.review_type === "draft";
  const rewriting = status === "running" && Boolean(caseData.draft);
  // Before the case starts, the conversation is just the email itself.
  const messages =
    caseData.messages.length > 0
      ? caseData.messages
      : [{ from: "organiser", text: `From: ${email.sender}\nSubject: ${email.subject}\n\n${email.body}` }];
  // The short first reply matters until a full reply has been sent.
  const showAcknowledgement = caseData.acknowledgement && caseData.messages.length === 1;

  return (
    <section className="panel">
      <div className="case-head">
        <h2>{email.subject}</h2>
        <span className={`status status-${status}`}>{t(`status_${status}`)}</span>
        {status !== "new" && status !== "running" && (
          <button className="link" disabled={busy} onClick={actions.reset}>
            {t("startOver")}
          </button>
        )}
      </div>

      {messages.map((message, index) => (
        <article key={index} className={`message message-${message.from}`}>
          <h3>{t(message.from)}</h3>
          <pre>{message.text}</pre>
        </article>
      ))}

      {showAcknowledgement && (
        <article className="message message-draft">
          <h3>{t("acknowledgement")}</h3>
          <pre>{caseData.acknowledgement}</pre>
        </article>
      )}

      {actionError && <div className="banner banner-error">{actionError}</div>}

      {status === "new" && (
        <RelatedCase email={email} onStart={actions.start} onAttach={actions.attach} busy={busy} t={t} />
      )}

      {status === "running" && <div className="banner banner-working">{t("working")}</div>}

      {/* A failed run. The status is "error" when earlier steps were saved, and
          "new" when the failure came before anything was saved. */}
      {caseData.error && status !== "running" && (
        <div className="banner banner-error">
          <strong>{t("errorTitle")}</strong>
          <p>{caseData.error}</p>
          {status === "error" && (
            <button disabled={busy} onClick={actions.retry}>
              {t("retry")}
            </button>
          )}
        </div>
      )}

      {/* The draft. While the assistant works on it (a rewrite was asked for)
          it stays visible but locked: the final version is not there yet. */}
      {(reviewingDraft || rewriting) && (
        <DraftReview caseData={caseData} onAnswer={actions.review} busy={busy} locked={rewriting} t={t} />
      )}

      {status === "waiting_for_review" && caseData.review_type === "knowledge" && (
        <KnowledgeReview caseData={caseData} onAnswer={actions.knowledge} busy={busy} t={t} />
      )}

      {["reply_sent", "event_confirmed", "handled_manually"].includes(status) && (
        <ReplyBox onSend={actions.reply} busy={busy} t={t} />
      )}
    </section>
  );
}

// The organiser's answer, typed in by hand until a mailbox is connected.
function ReplyBox({ onSend, busy, t }) {
  const [text, setText] = useState("");
  return (
    <div className="box">
      <h3>{t("replyTitle")}</h3>
      <p className="muted">{t("replyHint")}</p>
      <textarea rows={5} value={text} onChange={(event) => setText(event.target.value)} />
      <button className="primary" disabled={busy || !text.trim()} onClick={() => onSend(text)}>
        {t("replyButton")}
      </button>
    </div>
  );
}
