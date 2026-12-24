// "Report a problem" and "Share a suggestion", in the header of both pages
// (main page and admin page). One component, two kinds:
//
//   kind="problem"    (tools icon)     the comment is optional;
//                                      saved to backend/data/reports
//   kind="suggestion" (lightbulb icon) the comment is required ("Send" stays
//                                      off while it is empty);
//                                      saved to backend/data/reports/suggestions
//
// A click opens a small window: the volunteer writes a few words, then
// "Send". The server saves a snapshot of the selected case and of the app at
// this moment, for a developer to look at later (backend/app/reports.py).
// Nothing is sent by email.
//
// `context` is what the page shows right now (selected email, error message
// on screen, language, ...); it is saved together with the snapshot.

import { useState } from "react";
import { api } from "../api.js";
import { LightbulbIcon, ToolsIcon } from "./Icons.jsx";

// The texts (keys in strings.js) and the icon of each kind. `button` is the
// short word in the header, `title` the heading of the window.
const KINDS = {
  problem: {
    icon: ToolsIcon,
    button: "reportButton",
    title: "reportProblem",
    intro: "reportIntro",
    placeholder: "reportPlaceholder",
    saved: "reportSaved",
  },
  suggestion: {
    icon: LightbulbIcon,
    button: "suggestionButton",
    title: "shareSuggestion",
    intro: "suggestionIntro",
    placeholder: "suggestionPlaceholder",
    saved: "suggestionSaved",
  },
};

export default function ReportProblem({ kind = "problem", page, emailId, context, t }) {
  const texts = KINDS[kind];
  const Icon = texts.icon;

  const [open, setOpen] = useState(false);
  const [note, setNote] = useState("");
  const [sending, setSending] = useState(false);
  const [result, setResult] = useState(null); // { ok: true, file } or { error }
  const commentMissing = kind === "suggestion" && !note.trim(); // a suggestion needs words

  function close() {
    setOpen(false);
    setNote("");
    setResult(null);
  }

  async function send() {
    setSending(true);
    try {
      const answer = await api.report({ kind, note, page, email_id: emailId || null, client: context });
      setResult(answer);
    } catch (problem) {
      setResult({ error: problem.message });
    } finally {
      setSending(false);
    }
  }

  return (
    <>
      <button className="link icon-button" onClick={() => setOpen(true)}>
        <Icon />
        {t(texts.button)}
      </button>

      {open && (
        <div className="overlay" onClick={(event) => event.target === event.currentTarget && close()}>
          <section className="panel modal report-window">
            <h2>{t(texts.title)}</h2>
            {result?.ok ? (
              <>
                <p>{t(texts.saved)}</p>
                <p className="muted">
                  <code>
                    backend/data/reports/{kind === "suggestion" && "suggestions/"}
                    {result.file}
                  </code>
                </p>
                <button className="primary" onClick={close}>
                  {t("close")}
                </button>
              </>
            ) : (
              <>
                <p className="muted">{t(texts.intro)}</p>
                <textarea
                  rows={4}
                  value={note}
                  placeholder={t(texts.placeholder)}
                  onChange={(event) => setNote(event.target.value)}
                />
                {result?.error && <p className="banner banner-error">{result.error}</p>}
                <div className="row">
                  <button className="primary" disabled={sending || commentMissing} onClick={send}>
                    {t("reportSend")}
                  </button>
                  <button onClick={close}>{t("cancel")}</button>
                </div>
              </>
            )}
          </section>
        </div>
      )}
    </>
  );
}
