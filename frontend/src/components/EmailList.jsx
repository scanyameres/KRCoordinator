// Left column: the incoming emails, each with the status of its case.
// "Start over" next to the title forgets every case (see `resetAll` in App.jsx).
// Compact rows without frames, separated by a thin green line; the selected
// one is green with a dark bar; unread ones have a bold subject and a dot:
// that is done in styles.css (".email-list").

// The day an email arrived, short and in the chosen language:
// "23 Nov" / "23. Nov.", with the year only if it is not this year.
function receivedDate(isoText, language) {
  const date = new Date(isoText);
  if (Number.isNaN(date.getTime())) return ""; // no usable date: show nothing
  const options = { day: "numeric", month: "short" };
  if (date.getFullYear() !== new Date().getFullYear()) options.year = "numeric";
  return date.toLocaleDateString(language === "de" ? "de-DE" : "en-GB", options);
}

export default function EmailList({ emails, selectedId, onSelect, onResetAll, busy, language, t }) {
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
              className={[
                "email",
                email.id === selectedId && "email-selected",
                !email.read && "email-unread", // bold subject and a dot
              ].filter(Boolean).join(" ")}
              onClick={() => onSelect(email.id)}
            >
              {/* Subject on the left, the day it arrived on the right */}
              <span className="email-top">
                <span className="email-subject">{email.subject}</span>
                <span className="email-date">{receivedDate(email.received_at, language)}</span>
              </span>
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
