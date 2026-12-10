// Left column: the incoming emails, each with the status of its case.
// "Start over" next to the title forgets every case (see `resetAll` in App.jsx).
// The boxes alternate between two background tones and the selected one is
// green with a dark bar: that is done in styles.css (".email-list").

export default function EmailList({ emails, selectedId, onSelect, onResetAll, busy, t }) {
  return (
    <section className="panel">
      <div className="panel-head">
        <h2>{t("emails")}</h2>
        <button className="link" disabled={busy} onClick={onResetAll}>
          {t("startOverAll")}
        </button>
      </div>
      <ul className="email-list">
        {emails.map((email) => (
          <li key={email.id}>
            <button
              className={email.id === selectedId ? "email email-selected" : "email"}
              onClick={() => onSelect(email.id)}
            >
              <span className="email-subject">{email.subject}</span>
              <span className="muted">{email.sender.split("<")[0].trim()}</span>
              <span className={`status status-${email.status}`}>{t(`status_${email.status}`)}</span>
              {/* An email that was added to the case of an earlier email */}
              {email.case_id !== email.id && (
                <span className="muted">
                  {t("partOf")} {emails.find((other) => other.id === email.case_id)?.subject}
                </span>
              )}
            </button>
          </li>
        ))}
      </ul>
    </section>
  );
}
