// Right column: what the assistant knows about the case.
//   - what kind of request it is (the triage result)
//   - for an event request: the event details, each coloured by its status
//     (confirmed, in discussion, missing), and the results of the three checks;
//     the calendar check can open a small calendar (CalendarPreview.jsx)
//   - for any other request, and for a later email about a confirmed event:
//     the assistant's notes on its answer
//   - the notes of a check are cut to two lines; "Expand" shows all of them
//   - a warning if sources disagree, and the trail of steps taken so far

import { useState } from "react";
import CalendarPreview from "./CalendarPreview.jsx";

const CHECKS = ["values", "calendar", "infrastructure"];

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

// An event request: the details table and the three checks.
function EventInfo({ caseData, started, t }) {
  const [showCalendar, setShowCalendar] = useState(false); // opened on demand
  const requestedDate = caseData.details.find((detail) => detail.name === "date")?.value;
  const entry = caseData.calendar_event; // set once the event is confirmed

  return (
    <>
      {entry && (
        <p className="banner banner-ok">
          <strong>{t("inCalendar")}</strong> {entry.date} · {entry.start}–{entry.end} · {entry.title}
        </p>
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

      <h2>{t("checks")}</h2>
      {CHECKS.map((name) => {
        const check = caseData.checks[name];
        return (
          <Check
            key={name}
            title={t(`check_${name}`)}
            label={check && t(`check_${check.status}`)}
            labelClass={check && `check-${check.status}`}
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
              <CalendarPreview requestedDate={requestedDate} t={t} />
            )}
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
        {check && (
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

// One value in the details table: the value, or a "missing" / "optional" mark.
function DetailValue({ detail, started, t }) {
  if (detail.value === null) {
    if (!detail.mandatory) return <span className="muted">{t("optional")}</span>;
    if (!started) return <span className="muted">–</span>;
    return t("missing");
  }
  if (detail.value === true) return t("yes");
  if (detail.value === false) return t("no");
  return detail.value;
}
