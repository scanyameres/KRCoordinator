// Middle column: the conversation, and below it whatever the volunteer can
// do next. What is shown depends on the status of the case:
//
//   new                 the email, and whether it belongs to an open case
//                       (RelatedCase: add it there, or start a new case)
//   running             a note that the assistant is working. During a
//                       rewrite the old draft stays visible, but locked
//   waiting_for_review  the draft with approve / rewrite / reject (DraftReview),
//                       or the facts found in the volunteer's input (KnowledgeReview),
//                       or calendar changes the assistant proposes while
//                       rewriting (CalendarApproval; the old draft stays locked)
//   reply_sent,
//   event_confirmed,
//   event_cancelled,
//   handled_manually    a box to type in the organiser's answer
//   error               the error and a retry button
//   ignored             a note that the email asks for nothing (a bill,
//                       spam...) and the reason; nothing else to do here
//
// When something new appears in the same case (a draft, new buttons, a
// message), the panel scrolls down a little to it, leaving the end of the
// previous email visible (`useScrollToNew`).

import { useEffect, useRef, useState } from "react";
import CalendarApproval from "./CalendarApproval.jsx";
import DraftReview from "./DraftReview.jsx";
import KnowledgeReview from "./KnowledgeReview.jsx";
import RelatedCase from "./RelatedCase.jsx";
import StatusLabel from "./StatusLabel.jsx";
// The Kulturraum logo, shown small in the corner of the Kulturraum's replies.
import logo from "../assets/kr_logo_bckg.png";

// How much of the content above stays visible when the panel scrolls to
// something new, in pixels.
const KEEP_VISIBLE = 110;

// Scroll the panel down to `target` when `content` changes, but only while
// the same case (`caseId`) stays selected, and never upwards: the volunteer
// may have scrolled further down on their own. `content` is a short text
// that changes whenever something new is shown (see CasePanel).
function useScrollToNew(panel, target, caseId, content) {
  const last = useRef({ caseId, content });
  useEffect(() => {
    const before = last.current;
    last.current = { caseId, content };
    if (before.caseId !== caseId || before.content === content) return;
    if (!panel.current || !target.current) return;
    // Where the target is inside the panel's content, minus the part to keep.
    const box = panel.current;
    const top = target.current.getBoundingClientRect().top - box.getBoundingClientRect().top + box.scrollTop - KEEP_VISIBLE;
    if (top > box.scrollTop) box.scrollTo({ top, behavior: "smooth" });
  }, [panel, target, caseId, content]);
}

export default function CasePanel({ email, caseData, actions, busy, actionError, t }) {
  const panel = useRef(null); // the scrolling panel
  const below = useRef(null); // everything below the conversation
  // What is shown below the conversation, in short: it changes when a
  // draft, a review or a new message comes in.
  const content = caseData
    ? [caseData.messages.length, caseData.status, caseData.review_type, caseData.draft].join("|")
    : "";
  useScrollToNew(panel, below, caseData?.id, content);

  if (!email || !caseData) {
    return (
      <section className="panel">
        <p className="muted">{t("selectEmail")}</p>
      </section>
    );
  }

  const status = caseData.status;
  const reviewingDraft = status === "waiting_for_review" && caseData.review_type === "draft";
  const approvingCalendar = status === "waiting_for_review" && caseData.review_type === "calendar";
  // The rewrite is not finished while the assistant works, or while it waits
  // for the approval of calendar changes.
  const rewriting = (status === "running" || approvingCalendar) && Boolean(caseData.draft);
  // Before the case starts, the conversation is just the email itself.
  const messages =
    caseData.messages.length > 0
      ? caseData.messages
      : [{ from: "organiser", text: `From: ${email.sender}\nSubject: ${email.subject}\n\n${email.body}` }];
  // The short first reply matters until a full reply has been sent.
  const showAcknowledgement = caseData.acknowledgement && caseData.messages.length === 1;

  return (
    <section className="panel" ref={panel}>
      <div className="case-head">
        <h2>{email.subject}</h2>
        <StatusLabel status={status} eventStatus={caseData.event_status} t={t} />
        {status !== "new" && status !== "running" && (
          <button className="link" disabled={busy} onClick={actions.reset}>
            {t("startOver")}
          </button>
        )}
      </div>

      {/* The organiser's messages get a round icon with the sender's initials
          on the left; the Kulturraum's replies get the small logo top right. */}
      {messages.map((message, index) => (
        <article key={index} className={`message message-${message.from}`}>
          {message.from === "organiser" && <span className="avatar">{initials(email.sender)}</span>}
          {message.from === "kulturraum" && <img className="message-logo" src={logo} alt="" />}
          <div className="message-body">
            <h3>{t(message.from)}</h3>
            <pre>{message.text}</pre>
          </div>
        </article>
      ))}

      {showAcknowledgement && (
        <article className="message message-draft">
          <h3>{t(caseData.acknowledgement_sent ? "acknowledgementSent" : "acknowledgement")}</h3>
          <pre>{caseData.acknowledgement}</pre>
        </article>
      )}

      {/* The scroll target for something new (see useScrollToNew). */}
      <div ref={below} />

      {actionError && <div className="banner banner-error">{actionError}</div>}

      {status === "new" && (
        <RelatedCase email={email} onStart={actions.start} onAttach={actions.attach} busy={busy} t={t} />
      )}

      {status === "running" && <div className="banner banner-working">{t("working")}</div>}

      {/* Scope check: a bill, a payment confirmation or spam. The assistant
          stopped after sorting it; the volunteer decides outside the tool. */}
      {status === "ignored" && (
        <div className="banner banner-ignored">
          <p>{t("ignoredNote")}</p>
          {caseData.category_reason && <p className="muted">{caseData.category_reason}</p>}
        </div>
      )}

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

      {approvingCalendar && (
        <CalendarApproval caseData={caseData} onAnswer={actions.calendar} busy={busy} t={t} />
      )}

      {["reply_sent", "event_confirmed", "event_cancelled", "handled_manually"].includes(status) && (
        <ReplyBox onSend={actions.reply} busy={busy} t={t} />
      )}
    </section>
  );
}

// Two letters for the sender's icon. The sender looks like
// "Maren Oltmann <maren.oltmann@example.org>" or just an address.
//   name and surname -> first letters of the first and last word ("MO")
//   one word         -> its first two letters ("Ma")
//   no name          -> the same rules on the address before the @,
//                       split at dots, dashes and underscores ("t.reiner" -> "TR")
function initials(sender) {
  const address = (sender.match(/<(.*)>/)?.[1] ?? sender).trim();
  let name = sender.replace(/<.*>/, "").replace(/"/g, "").trim();
  if (!name || name.includes("@")) name = address.split("@")[0];
  const words = name.split(/[\s._-]+/).filter(Boolean);
  if (words.length === 0) return "?";
  if (words.length === 1) return words[0].slice(0, 2).toUpperCase();
  return (words[0][0] + words[words.length - 1][0]).toUpperCase();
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
