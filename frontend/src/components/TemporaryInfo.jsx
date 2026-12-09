// Left column, below the emails: facts that are only true for a while
// ("this week only 10 chairs"). They come from backend/knowledge/
// temporary_information.md; the assistant ignores them after their end date.

export default function TemporaryInfo({ entries, t }) {
  return (
    <section className="panel">
      <h2>{t("temporaryTitle")}</h2>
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
