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

// The icons are drawn in the button's text colour (currentColor), so they
// follow the colour of the link and its hover. Both use the same frame:
const ICON_FRAME = {
  width: 14,
  height: 14,
  viewBox: "0 0 24 24",
  fill: "none",
  stroke: "currentColor",
  strokeWidth: 2,
  strokeLinecap: "round",
  strokeLinejoin: "round",
  "aria-hidden": true,
};

// A small crossed hammer and wrench.
function ToolsIcon() {
  return (
    <svg {...ICON_FRAME}>
      {/* Wrench: handle from bottom left to top right, ring open at the top right */}
      <path d="M4 20 L14.5 9.5" />
      <path d="M20.45 6.39 A3.5 3.5 0 1 1 17.61 3.55" />
      {/* Hammer: handle from bottom right to top left, head across it */}
      <path d="M20 20 L8.6 8.6" />
      <path d="M11.4 5.8 L9.2 3.6 L3.6 9.2 L5.8 11.4 Z" />
    </svg>
  );
}

// A small lightbulb: the bulb, and two lines for its base.
function LightbulbIcon() {
  return (
    <svg {...ICON_FRAME}>
      <path d="M9 18 h6" />
      <path d="M10 21 h4" />
      <path d="M9 15 c0 -2 -3 -3.5 -3 -7 a6 6 0 0 1 12 0 c0 3.5 -3 5 -3 7 Z" />
    </svg>
  );
}

// The texts (keys in strings.js) and the icon of each kind.
const KINDS = {
  problem: {
    icon: ToolsIcon,
    title: "reportProblem",
    intro: "reportIntro",
    placeholder: "reportPlaceholder",
    saved: "reportSaved",
  },
  suggestion: {
    icon: LightbulbIcon,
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
      <button className="link report-button" onClick={() => setOpen(true)}>
        <Icon />
        {t(texts.title)}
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
