// Left column, below the emails: facts that are only true for a while
// ("this week only 10 chairs"). They come from backend/knowledge/
// temporary_information.md; the assistant ignores them after their end date.
//
// "Edit" turns the list into input fields. While editing, the component works
// on its own copy (`rows`); nothing is stored until "Save" is pressed.

import { useState } from "react";

export default function TemporaryInfo({ entries, onSave, t }) {
  const [rows, setRows] = useState(null); // the copy being edited; null = not editing
  const [error, setError] = useState("");

  // Change one field of one row.
  function change(index, field, value) {
    setRows(rows.map((row, i) => (i === index ? { ...row, [field]: value } : row)));
  }

  async function save() {
    try {
      await onSave(rows.map((row) => ({ ...row, fact: row.fact.trim() })));
      setRows(null);
      setError("");
    } catch (problem) {
      setError(problem.message);
    }
  }

  if (rows) {
    const complete = rows.every((row) => row.fact.trim() && row.until);
    return (
      <section className="panel">
        <h2>{t("temporaryTitle")}</h2>
        {rows.map((row, index) => (
          <div key={index} className="edit-row">
            <textarea
              rows={3}
              value={row.fact}
              placeholder={t("temporaryFact")}
              onChange={(event) => change(index, "fact", event.target.value)}
            />
            <div className="edit-line">
              <label>
                {t("until")}{" "}
                <input
                  type="date"
                  value={row.until}
                  onChange={(event) => change(index, "until", event.target.value)}
                />
              </label>
              <button className="link" onClick={() => setRows(rows.filter((_, i) => i !== index))}>
                {t("remove")}
              </button>
            </div>
          </div>
        ))}
        <button className="link" onClick={() => setRows([...rows, { fact: "", until: "" }])}>
          {t("addEntry")}
        </button>
        {error && <p className="banner banner-error">{error}</p>}
        <div className="row">
          <button className="primary" disabled={!complete} onClick={save}>
            {t("save")}
          </button>
          <button onClick={() => { setRows(null); setError(""); }}>{t("cancel")}</button>
        </div>
      </section>
    );
  }

  return (
    <section className="panel">
      <div className="panel-head">
        <h2>{t("temporaryTitle")}</h2>
        <button className="link" onClick={() => setRows(entries.map((entry) => ({ ...entry })))}>
          {t("edit")}
        </button>
      </div>
      {entries.length === 0 && <p className="muted">{t("temporaryNone")}</p>}
      <ul className="temporary">
        {entries.map((entry, index) => (
          <li key={index} className={entry.expired ? "muted" : ""}>
            {entry.fact}{" "}
            <span className="muted">
              ({entry.expired ? t("expired") : t("until")} {entry.until})
            </span>
          </li>
        ))}
      </ul>
    </section>
  );
}
