// "Report a problem", in the header of both pages (main page and admin page).
//
// A click opens a small window: the volunteer may write in a few words what
// went wrong, then "Send". The server saves a snapshot of the selected case
// and of the app at this moment into backend/data/reports, for a developer
// to look at later (backend/app/reports.py). Nothing is sent by email.
//
// `context` is what the page shows right now (selected email, error message
// on screen, language, ...); it is saved together with the snapshot.

import { useState } from "react";
import { api } from "../api.js";

export default function ReportProblem({ page, emailId, context, t }) {
  const [open, setOpen] = useState(false);
  const [note, setNote] = useState("");
  const [sending, setSending] = useState(false);
  const [result, setResult] = useState(null); // { ok: true, file } or { error }

  function close() {
    setOpen(false);
    setNote("");
    setResult(null);
  }

  async function send() {
    setSending(true);
    try {
      const answer = await api.report({ note, page, email_id: emailId || null, client: context });
      setResult(answer);
    } catch (problem) {
      setResult({ error: problem.message });
    } finally {
      setSending(false);
    }
  }

  return (
    <>
      <button className="link" onClick={() => setOpen(true)}>
        {t("reportProblem")}
      </button>

      {open && (
        <div className="overlay" onClick={(event) => event.target === event.currentTarget && close()}>
          <section className="panel modal report-window">
            <h2>{t("reportProblem")}</h2>
            {result?.ok ? (
              <>
                <p>{t("reportSaved")}</p>
                <p className="muted">
                  <code>backend/data/reports/{result.file}</code>
                </p>
                <button className="primary" onClick={close}>
                  {t("close")}
                </button>
              </>
            ) : (
              <>
                <p className="muted">{t("reportIntro")}</p>
                <textarea
                  rows={4}
                  value={note}
                  placeholder={t("reportPlaceholder")}
                  onChange={(event) => setNote(event.target.value)}
                />
                {result?.error && <p className="banner banner-error">{result.error}</p>}
                <div className="row">
                  <button className="primary" disabled={sending} onClick={send}>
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
