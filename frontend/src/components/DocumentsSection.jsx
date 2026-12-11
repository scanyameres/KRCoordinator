// The "Documents" part of the admin page: the Kulturraum documents the
// assistant reads (backend/knowledge/*.md), and a summary of the search index
// of past emails (RAG).
//
//   - Each document: its name, size and last change, and an "Edit" button.
//   - Editing is guarded twice, because a document changes what the assistant
//     believes for every future case:
//       1. "Edit" asks first whether the document should really be changed;
//       2. "Save" asks again, before anything is stored.
//     The text is edited in a large window; "Cancel" (or Escape) closes it
//     without storing. The server keeps a copy of the old text
//     (backend/data/document_history), so a wrong change can be undone.
//   - The search index is only shown (how many chunks, from how many
//     conversations, built when and with which model). It cannot be edited
//     here: it is built from the email export with
//     `uv run python -m app.build_past_emails`.
//
// The two questions use the browser's own confirm window (window.confirm),
// like "Start over" on the main page.

import { useEffect, useState } from "react";
import { api } from "../api.js";

export default function DocumentsSection({ language, t }) {
  const [data, setData] = useState(null); // { documents, past_emails_index } from the API
  const [editing, setEditing] = useState(null); // { name, text } while the window is open
  const [error, setError] = useState("");
  const [saved, setSaved] = useState(""); // the name of the document just saved

  const load = () => api.documents().then(setData).catch((e) => setError(e.message));
  useEffect(() => {
    load();
  }, []);

  // While the window is open, Escape closes it without saving.
  useEffect(() => {
    if (!editing) return;
    const onKey = (event) => event.key === "Escape" && setEditing(null);
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [editing]);

  // First warning: before the text is even opened for editing.
  async function startEditing(name) {
    if (!window.confirm(`${t("docEditConfirm")}\n\n${name}`)) return;
    try {
      const document = await api.document(name);
      setEditing(document);
      setError("");
      setSaved("");
    } catch (problem) {
      setError(problem.message);
    }
  }

  // Second warning: before the changed text is stored.
  async function save() {
    if (!window.confirm(`${t("docSaveConfirm")}\n\n${editing.name}`)) return;
    try {
      await api.saveDocument(editing.name, editing.text);
      setSaved(editing.name);
      setEditing(null);
      load(); // the size and the time of the last change are new
    } catch (problem) {
      setError(problem.message);
    }
  }

  // A time from the API ("2026-12-11T14:05") written the way the language writes it.
  const when = (iso) =>
    new Date(iso).toLocaleString(language, { dateStyle: "medium", timeStyle: "short" });

  return (
    <>
      <p className="muted">{t("docsNote")}</p>
      {error && <p className="banner banner-error">{error}</p>}
      {saved && <p className="muted">{t("docSaved")} <code>{saved}</code></p>}

      {data && (
        <table className="status-table doc-table">
          <tbody>
            {data.documents.map((document) => (
              <tr key={document.name}>
                <td>
                  <code>{document.name}</code>
                </td>
                <td className="muted">
                  {document.lines} {t("docLines")} · {when(document.changed)}
                </td>
                <td>
                  <button className="link" onClick={() => startEditing(document.name)}>
                    {t("edit")}
                  </button>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      )}

      {data && <IndexSummary index={data.past_emails_index} when={when} t={t} />}

      {/* The large window with the text. A click beside it does not close it,
          so a long edit is not lost by a stray click. */}
      {editing && (
        <div className="overlay">
          <section className="panel modal doc-editor">
            <div className="panel-head">
              <h2>
                <code>{editing.name}</code>
              </h2>
            </div>
            <p className="banner banner-warning">{t("docEditWarning")}</p>
            <textarea
              value={editing.text}
              onChange={(event) => setEditing({ ...editing, text: event.target.value })}
            />
            <div className="row">
              <button className="primary" disabled={!editing.text.trim()} onClick={save}>
                {t("save")}
              </button>
              <button onClick={() => setEditing(null)}>{t("cancel")}</button>
            </div>
          </section>
        </div>
      )}
    </>
  );
}

// The search index of past emails, read-only. One chunk is one past email.
function IndexSummary({ index, when, t }) {
  return (
    <div className="node-card">
      <strong>{t("indexTitle")}</strong>
      {!index.available ? (
        <p className="muted">{t("indexMissing")}</p>
      ) : (
        <table className="status-table">
          <tbody>
            <tr>
              <td>{t("indexChunks")}</td>
              <td>
                {index.chunks} ({t("indexChunkHint")})
              </td>
            </tr>
            <tr>
              <td>{t("indexConversations")}</td>
              <td>{index.conversations}</td>
            </tr>
            <tr>
              <td>{t("indexAverage")}</td>
              <td>{index.average_characters}</td>
            </tr>
            <tr>
              <td>{t("indexModel")}</td>
              <td>
                <code>{index.embedding_model}</code> ({index.vector_size} {t("indexDimensions")})
                {index.embedding_model !== index.embedding_model_now && (
                  <div className="flag flag-missing">{t("indexModelChanged")}</div>
                )}
              </td>
            </tr>
            <tr>
              <td>{t("indexBuilt")}</td>
              <td>
                {when(index.built)} · {index.megabytes} MB
              </td>
            </tr>
          </tbody>
        </table>
      )}
      <p className="muted">{t("indexReadOnly")}</p>
    </div>
  );
}
