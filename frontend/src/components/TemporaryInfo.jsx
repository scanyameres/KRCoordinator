// Left column, below the emails: the facts volunteers kept during reviews
// ("this week only 10 chairs"). They are kept in the long-term memory of the
// assistant (backend/app/planning/memory.py). The end date is optional: the assistant ignores
// a fact after its end date, and one without an end date until it is removed
// here. Facts meant to last are written into the documents by hand.
//
// Size: the panel is only as high as its content (styles.css,
// .temporary-panel), never more than a quarter of the column; longer lists
// scroll. With no facts it shows just its title and "Nothing at the moment".
//
// "Edit" turns the list into input fields. While editing, the component works
// on its own copy (`rows`); nothing is stored until "Save" is pressed.
// "Expand" shows the same fields in a large window in the middle of the
// screen; "Smaller view" (or a click next to the window, or Escape) puts them
// back into the column. What was typed is kept either way.

import { useEffect, useState } from "react";

export default function TemporaryInfo({ entries, onSave, t }) {
  const [rows, setRows] = useState(null); // the copy being edited; null = not editing
  const [expanded, setExpanded] = useState(false); // editing in the large window
  const [error, setError] = useState("");

  // While the large window is open, the Escape key makes it small again.
  useEffect(() => {
    if (!expanded) return;
    const onKey = (event) => event.key === "Escape" && setExpanded(false);
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey); // cleanup when it closes
  }, [expanded]);

  // Change one field of one row.
  function change(index, field, value) {
    setRows(rows.map((row, i) => (i === index ? { ...row, [field]: value } : row)));
  }

  function stopEditing() {
    setRows(null);
    setExpanded(false);
    setError("");
  }

  async function save() {
    try {
      // An empty date field is sent as null: no end date.
      await onSave(rows.map((row) => ({ ...row, fact: row.fact.trim(), until: row.until || null })));
      stopEditing();
    } catch (problem) {
      setError(problem.message);
    }
  }

  if (rows) {
    const complete = rows.every((row) => row.fact.trim()); // the end date is optional
    const form = (
      <section className={expanded ? "panel modal" : "panel temporary-panel"}>
        <div className="panel-head">
          <h2>{t("temporaryTitle")}</h2>
          <button className="link" onClick={() => setExpanded(!expanded)}>
            {t(expanded ? "shrink" : "expand")}
          </button>
        </div>
        {rows.map((row, index) => (
          <div key={index} className="edit-row">
            <textarea
              rows={expanded ? 4 : 3}
              value={row.fact}
              placeholder={t("temporaryFact")}
              onChange={(event) => change(index, "fact", event.target.value)}
            />
            <div className="edit-line">
              <label>
                {t("until")}{" "}
                <input
                  type="date"
                  value={row.until || ""}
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
          <button onClick={stopEditing}>{t("cancel")}</button>
        </div>
      </section>
    );

    if (!expanded) return form;

    // The large window: a dimmed layer over the whole page, the form in its
    // middle. A click on the dimmed part (not on the form) makes it small again.
    // The column keeps a small note so it does not jump while the window is open.
    return (
      <>
        <section className="panel temporary-panel">
          <h2>{t("temporaryTitle")}</h2>
          <p className="muted">…</p>
        </section>
        <div
          className="overlay"
          onClick={(event) => event.target === event.currentTarget && setExpanded(false)}
        >
          {form}
        </div>
      </>
    );
  }

  return (
    <section className="panel temporary-panel">
      <div className="panel-head">
        <h2>{t("temporaryTitle")}</h2>
        <button className="link" onClick={() => setRows(entries.map((entry) => ({ ...entry })))}>
          {t("edit")}
        </button>
      </div>
      {entries.length === 0 ? (
        <p className="muted temporary-none">{t("temporaryNone")}</p>
      ) : (
        <ul className="temporary">
          {entries.map((entry, index) => (
            <li key={index} className={entry.expired ? "muted" : ""}>
              {entry.fact}{" "}
              <span className="muted">
                ({entry.until ? `${entry.expired ? t("expired") : t("until")} ${entry.until}` : t("noEndDate")})
              </span>
            </li>
          ))}
        </ul>
      )}
    </section>
  );
}
