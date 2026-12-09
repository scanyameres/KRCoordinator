// Left column: the incoming emails, each with the status of its case.

export default function EmailList({ emails, selectedId, onSelect, t }) {
  return (
    <section className="panel">
      <h2>{t("emails")}</h2>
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
