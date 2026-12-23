// Left column: the incoming emails, each with the status of its case.
// "Start over" next to the title forgets every case (see `resetAll` in App.jsx).
// Compact rows without frames, separated by a thin green line; the selected
// one is green with a dark bar; unread ones have a bold subject and a dot:
// that is done in styles.css (".email-list").
// Above the list, two filters narrow it down (only in the browser, nothing is
// asked from the API): a search over subject and sender, and a status filter
// (see FILTERS below). Each status option starts with how many emails it
// would show. A short line says how many emails are hidden.
// An email whose case waits for a staff decision (a regular series, a big
// group, a date held by another request…) carries an orange "Staff to decide"
// marker; the filter of that name shows only those.

import { useState } from "react";
import StatusLabel from "./StatusLabel.jsx";

// Statuses that need a volunteer, and statuses where nothing is left to do.
// "running" is in neither: the assistant is still working on it.
const TODO = ["new", "error", "waiting_for_review"];
const DONE = ["reply_sent", "event_confirmed", "event_cancelled", "handled_manually", "ignored"];

// The status filter: each option keeps the emails for which its test is true.
// The statuses come from the backend (planning/cases.py, case_status).
const FILTERS = {
  all: () => true,
  todo: (email) => TODO.includes(email.status),
  unread: (email) => !email.read,
  waiting_for_review: (email) => email.status === "waiting_for_review",
  staff: (email) => email.staff_to_decide,
  done: (email) => DONE.includes(email.status),
};

// Does the search text appear in the subject or the sender? (case ignored)
function matchesSearch(email, search) {
  const text = search.trim().toLowerCase();
  if (!text) return true;
  return `${email.subject} ${email.sender}`.toLowerCase().includes(text);
}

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
  const [search, setSearch] = useState("");
  const [filter, setFilter] = useState("all");
  // The emails that match the search text; the status filter then narrows
  // them down further. Each option in the dropdown shows how many of these
  // emails it would keep, e.g. "3 · Unread".
  const searched = emails.filter((email) => matchesSearch(email, search));
  const shown = searched.filter(FILTERS[filter]);
  const hidden = emails.length - shown.length;

  return (
    <section className="panel">
      <div className="panel-head">
        <h2>{t("emails")}</h2>
        <button className="link" disabled={busy} onClick={onResetAll}>
          {t("startOverAll")}
        </button>
      </div>
      <div className="email-filters">
        <input
          type="text"
          value={search}
          placeholder={t("filterSearch")}
          title={t("filterSearchHint")}
          onChange={(event) => setSearch(event.target.value)}
        />
        <select value={filter} onChange={(event) => setFilter(event.target.value)}>
          {Object.keys(FILTERS).map((key) => (
            <option key={key} value={key}>
              {searched.filter(FILTERS[key]).length} · {t(`filter_${key}`)}
            </option>
          ))}
        </select>
      </div>
      {hidden > 0 && (
        <p className="muted email-filter-note">
          {hidden} {t("filterHidden")}{" "}
          <button className="link" onClick={() => { setSearch(""); setFilter("all"); }}>
            {t("filterClear")}
          </button>
        </p>
      )}
      <ul className="email-list">
        {shown.map((email) => (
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
              <StatusLabel status={email.status} eventStatus={email.event_status} t={t} />
              {email.staff_to_decide && <span className="staff-marker">{t("staffMarker")}</span>}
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
