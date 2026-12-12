// Right column: what the assistant knows about the case.
//   - what kind of request it is (the triage result)
//   - for an event request: the event details, each coloured by its status
//     (confirmed, in discussion, missing or doesn't work), and the results of the four checks;
//     the calendar check can open a small calendar (CalendarPreview.jsx), the
//     past-emails check lists similar past conversations and the earlier
//     reply the draft builds on
//   - for any other request, and for a later email about a confirmed event:
//     the assistant's notes on its answer
//   - the notes of a check are cut to two lines; "Expand" shows all of them
//   - a warning if sources disagree, and the trail of steps taken so far
//   - "Staff to decide": the points staff should decide before the event is
//     confirmed (worked out by the backend, `staff_reasons` in nodes.py)
//   - for an event with several dates: every date, a taken one in red

import { useState } from "react";
import CalendarPreview from "./CalendarPreview.jsx";

const CHECKS = ["values", "calendar", "infrastructure", "past_emails"];

export default function CaseInfo({ caseData, t }) {
  if (!caseData) return <section className="panel" />;

  const started = caseData.steps.length > 0;
  // Until the triage has run we do not know the kind, and show the event layout.
  const isEvent = !caseData.category || caseData.category === "event_planning";

  return (
    <section className="panel">
      {caseData.category && (
        <div className="check">
          <div className="check-head">
            <strong>{t("category")}</strong>
            <span className="status">{t(`category_${caseData.category}`)}</span>
          </div>
          <p>{caseData.category_reason}</p>
        </div>
      )}

      {isEvent && <EventInfo caseData={caseData} started={started} t={t} />}
      {(!isEvent || caseData.path === "general") && (
        <GeneralInfo check={caseData.general_check} t={t} />
      )}

      {caseData.conflicts.length > 0 && (
        <div className="banner banner-warning">
          <strong>{t("conflictsTitle")}</strong>
          <ul>
            {caseData.conflicts.map((conflict, index) => (
              <li key={index}>{conflict}</li>
            ))}
          </ul>
          <p className="muted">{t("conflictsHint")}</p>
        </div>
      )}

      <h2>{t("steps")}</h2>
      <ol className="steps">
        {caseData.steps.map((step, index) => (
          <li key={index}>{step}</li>
        ))}
      </ol>
    </section>
  );
}

// An event request: the details table and the four checks.
function EventInfo({ caseData, started, t }) {
  const [showCalendar, setShowCalendar] = useState(false); // opened on demand
  const requestedDates = caseData.sessions.map((session) => session.date).filter(Boolean);
  const entries = caseData.calendar_events; // set once the event is confirmed

  return (
    <>
      {entries.length > 0 && (
        <div className="banner banner-ok">
          <strong>{t("inCalendar")}</strong>
          {entries.map((entry) => (
            <div key={entry.id}>
              {entry.date} · {entry.start}–{entry.end} · {entry.title}
            </div>
          ))}
        </div>
      )}
      {caseData.staff_reasons.length > 0 && (
        <div className="banner banner-staff">
          <strong>{t("staffTitle")}</strong>
          <ul>
            {caseData.staff_reasons.map((reason, index) => (
              <li key={index}>{reason}</li>
            ))}
          </ul>
          <p className="muted">{t("staffHint")}</p>
        </div>
      )}
      <h2>{t("details")}</h2>
      {!started && <p className="muted">{t("notStarted")}</p>}
      {started && (
        <p className="detail-legend">
          <i className="dot detail-confirmed" /> {t("detailConfirmed")}
          <i className="dot detail-in_discussion" /> {t("detailInDiscussion")}
          <i className="dot detail-missing" /> {t("missing")}
        </p>
      )}
      {/* One row per detail. The row's colour shows the detail's status. */}
      <table className="details">
        <tbody>
          {caseData.details.map((detail) => (
            <tr key={detail.name} className={started ? `detail-${detail.status}` : ""}>
              <th>{t(`detail_${detail.name}`)}</th>
              <td>
                <DetailValue detail={detail} started={started} t={t} />
              </td>
            </tr>
          ))}
        </tbody>
      </table>
      {caseData.sessions.length > 1 && <Sessions caseData={caseData} t={t} />}

      <h2>{t("checks")}</h2>
      {CHECKS.map((name) => {
        const check = caseData.checks[name];
        return (
          <Check
            key={name}
            title={t(`check_${name}`)}
            label={check && t(check.skipped ? "check_skipped" : `check_${check.status}`)}
            labelClass={check && (check.skipped ? "check-skipped" : `check-${check.status}`)}
            check={check}
            t={t}
            action={
              name === "calendar" && (
                <button className="link" onClick={() => setShowCalendar(!showCalendar)}>
                  {t(showCalendar ? "calendarHide" : "calendarShow")}
                </button>
              )
            }
          >
            {name === "calendar" && showCalendar && (
              <CalendarPreview requestedDates={requestedDates} caseId={caseData.id} t={t} />
            )}
            {name === "past_emails" && check && <PastEmails check={check} t={t} />}
          </Check>
        );
      })}
    </>
  );
}

// One check: a head line (name, result, confidence) and the notes. The notes
// are cut to two lines until "Expand" is clicked.
//   check     the result from the API ({ notes, confidence, ... }), or null
//   action    an extra link in the head line (e.g. "Show calendar")
//   children  shown below the notes (e.g. the calendar)
function Check({ title, label, labelClass, check, action, children, t }) {
  const [expanded, setExpanded] = useState(false);
  return (
    <div className="check">
      <div className="check-head">
        {title && <strong>{title}</strong>}
        {check && <span className={`status ${labelClass}`}>{label}</span>}
        {check && !check.skipped && (
          <span className="muted" title={t("confidence")}>
            {Math.round(check.confidence * 100)}%
          </span>
        )}
        {check && (
          <button className="link" onClick={() => setExpanded(!expanded)}>
            {t(expanded ? "collapse" : "expand")}
          </button>
        )}
        {action}
      </div>
      <p className={check ? (expanded ? "" : "clamp") : "muted"}>{check ? check.notes : "–"}</p>
      {children}
    </div>
  );
}

// What the past-emails check found besides its notes: the similar past
// conversations, and the earlier reply the draft builds on (folded away
// until clicked, because it can be long).
function PastEmails({ check, t }) {
  const reply = check.reusable_reply;
  return (
    <>
      {check.similar.length > 0 && (
        <ul className="past-emails">
          {check.similar.map((item) => (
            <li key={item.thread_id}>
              <code>{item.thread_id}</code>: {item.why}
            </li>
          ))}
        </ul>
      )}
      {reply && (
        <details className="past-reply">
          <summary>
            {t("pastReply")} <code>{reply.thread_id}</code> · {reply.date}
          </summary>
          <p className="muted">{reply.why}</p>
          <pre>{reply.text}</pre>
        </details>
      )}
    </>
  );
}

// Any other request: what the assistant found in the documents.
function GeneralInfo({ check, t }) {
  return (
    <>
      <h2>{t("generalNotes")}</h2>
      <Check
        label={check && t(check.needs_human ? "needsHuman" : "answeredFromDocs")}
        labelClass={check && `check-${check.needs_human ? "missing_info" : "ok"}`}
        check={check}
        t={t}
      />
    </>
  );
}

// An event with several dates: a warning and every date. A date the calendar
// check found taken is red. (The first date is also in the table above.)
function Sessions({ caseData, t }) {
  return (
    <div className="banner banner-warning">
      <strong>{t("datesTitle")}</strong>
      <p>{t(caseData.series ? "seriesDates" : "severalDates")}</p>
      <ul className="sessions">
        {caseData.sessions.map((session, index) => (
          <li key={index} className={session.taken ? "session-taken" : ""}>
            {session.date || "?"} · {session.start || "?"}–{session.end || "?"}
            {session.taken && ` – ${t("dateTaken")}`}
          </li>
        ))}
      </ul>
    </div>
  );
}

// One value in the details table: the value, or a "missing" / "optional" mark.
// A value a check ruled out (e.g. a date that is taken) gets "doesn't work".
function DetailValue({ detail, started, t }) {
  if (detail.value === null) {
    if (!detail.mandatory) return <span className="muted">{t("optional")}</span>;
    if (!started) return <span className="muted">–</span>;
    // Still red, but the volunteer sees that the draft already asks for it.
    return t(detail.asked ? "missingAsked" : "missing");
  }
  if (detail.status === "rejected") return `${detail.value} – ${t("detailRejected")}`;
  if (detail.value === true) return t("yes");
  if (detail.value === false) return t("no");
  return detail.value;
}
