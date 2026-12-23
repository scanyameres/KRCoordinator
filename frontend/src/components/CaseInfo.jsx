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
//     (for the past emails also the list of similar conversations)
//   - with Google Calendar: links that open it (the calendar check, and the
//     sign that all dates are in the calendar)
//   - a warning if sources disagree, and the trail of steps taken so far
//     (folded away until clicked)
//   - "Staff to decide": the points staff should decide before the event is
//     confirmed (worked out by the backend, `staff_reasons` in nodes.py)
//   - "Rules and values": a row under the details with the result of the
//     values check (fits / unclear / doesn't fit), coloured like a detail.
//     Not a detail of the event, so it cannot be edited; staff accept a
//     doubt about it with its tick box in "Edit details"
//   - for an event with several dates: every date, a taken one in red
//   - "Edit details": the one place where staff override the assistant,
//     while a draft waits for review. The form has
//       - a field per detail, for values agreed outside the emails (e.g. on
//         the phone); they then hold over what the assistant reads from the
//         emails ("set by staff"), and the checks run again;
//       - a tick box per doubt (a point under "Staff to decide", a check that
//         is not plainly ok, a detail in discussion or ruled out): staff say
//         it is fine ("accepted by staff"). The backend lists them
//         (`acceptable`); a new email from the organiser clears them.
//     "Save details" sends both as one review answer {action: "details",
//     details, accept}; the assistant then writes a new draft.
//     Ticking a taken date can double-book the room: it is red, and saving
//     asks again in a popup (`risky_accepts` from the backend, which also
//     refuses it without that yes).

import { useEffect, useState } from "react";
import CalendarPreview from "./CalendarPreview.jsx";
import HelpIcon from "./HelpIcon.jsx";

const CHECKS = ["values", "calendar", "infrastructure", "past_emails"];

// `onAnswer` sends a review answer (the same as the buttons under the draft).
export default function CaseInfo({ caseData, onAnswer, busy, t }) {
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

      {isEvent && <EventInfo caseData={caseData} started={started} onAnswer={onAnswer} busy={busy} t={t} />}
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

      {/* Folded away until clicked: most volunteers do not need it. */}
      <details className="steps-box">
        <summary>
          {t("steps")} ({caseData.steps.length})
        </summary>
        <ol className="steps">
          {caseData.steps.map((step, index) => (
            <li key={index}>{step}</li>
          ))}
        </ol>
      </details>
    </section>
  );
}

// An event request: the details table and the four checks.
function EventInfo({ caseData, started, onAnswer, busy, t }) {
  const [showCalendar, setShowCalendar] = useState(false); // opened on demand
  const [editing, setEditing] = useState(false); // the details table as a form
  const [values, setValues] = useState({}); // the form's values, by detail name
  const requestedDates = caseData.sessions.map((session) => session.date).filter(Boolean);
  const entries = caseData.calendar_events; // set once the event is confirmed
  // Details can be edited while a draft waits for review and the event, or a
  // change of a confirmed event, is not confirmed yet.
  const canEdit =
    caseData.status === "waiting_for_review" &&
    caseData.review_type === "draft" &&
    caseData.in_planning;

  // Another case selected, or the review is over: leave the form.
  useEffect(() => {
    setEditing(false);
  }, [caseData.id, canEdit]);

  const [ticked, setTicked] = useState([]); // the doubts ticked in the form, as keys

  function startEditing() {
    setValues(Object.fromEntries(caseData.details.map((d) => [d.name, d.value ?? ""])));
    setTicked([]);
    setEditing(true);
  }

  // The words next to a tick box, worked out from its key.
  function acceptLabel(key) {
    const [kind, name] = key.split(":");
    if (kind === "detail") {
      const detail = caseData.details.find((d) => d.name === name);
      return `${t(`detail_${name}`)}: ${detail && detail.value !== null ? String(detail.value) : "–"}`;
    }
    if (kind === "check") {
      const check = caseData.checks[name.replace("_check", "")];
      return `${t(`check_${name.replace("_check", "")}`)}: ${check ? t(`check_${check.status}`) : ""}`;
    }
    const reason = caseData.staff_reasons.find((r) => r.key === key);
    return reason ? reason.text : key;
  }

  // Send what changed, and every detail "in discussion": saving settles it
  // as it stands. An emptied field sends "": the staff value is removed and
  // what the assistant reads from the emails counts again.
  function saveDetails() {
    const changes = {};
    for (const detail of caseData.details) {
      const value = typeof values[detail.name] === "string" ? values[detail.name].trim() : values[detail.name];
      const changed = value !== (detail.value ?? "");
      const settles = detail.status === "in_discussion" && value !== "";
      if (changed || settles) changes[detail.name] = value;
    }
    // A ticked taken date: ask again before saving.
    const risky = ticked.some((key) => caseData.risky_accepts.includes(key));
    if (risky && !window.confirm(t("takenDateWarning").replace("{dates}", caseData.taken_dates.join(", ")))) return;
    setEditing(false);
    if (Object.keys(changes).length > 0 || ticked.length > 0) {
      onAnswer({ action: "details", details: changes, accept: ticked, confirm_risk: risky });
    }
  }

  return (
    <>
      {/* The confirmation sign: shown only when every date of the event is
          in the calendar, read back from it (in Google Calendar when that is
          the source). Otherwise a warning lists what is missing. */}
      {entries.length > 0 && (
        <div className={caseData.calendar_missing.length ? "banner banner-warning" : "banner banner-ok"}>
          <strong>
            {caseData.calendar_missing.length
              ? t("inCalendar")
              : t(`calendarAllIn_${caseData.calendar_source}`).replace("{n}", entries.length)}
          </strong>
          {caseData.calendar_url && <CalendarLink url={caseData.calendar_url} t={t} />}
          {entries.map((entry) => (
            <div key={entry.id}>
              {entry.date} · {entry.start}–{entry.end} · {entry.title}
            </div>
          ))}
          {caseData.calendar_missing.length > 0 && (
            <>
              <strong>{t("calendarNotAllIn")}</strong>
              <ul>
                {caseData.calendar_missing.map((item) => (
                  <li key={item}>{item}</li>
                ))}
              </ul>
            </>
          )}
        </div>
      )}
      {/* The organiser wants to change the confirmed event: the details below
          are the wished ones, the calendar entry above still holds. */}
      {caseData.changing && <p className="banner banner-info">{t("changingNote")}</p>}
      {caseData.cancelling && <p className="banner banner-warning">{t("cancellingNote")}</p>}
      {caseData.event_status === "cancelled" && <p className="banner banner-info">{t("cancelledNote")}</p>}
      {caseData.staff_reasons.length > 0 && (
        <div className="banner banner-staff">
          <span className="with-help">
            <strong>{t("staffTitle")}</strong>
          </span>
          <ul>
            {caseData.staff_reasons.map((reason) => (
              <li key={reason.key}>
                {reason.text}
              </li>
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
                {editing ? (
                  <DetailInput
                    detail={detail}
                    value={values[detail.name]}
                    onChange={(value) => setValues({ ...values, [detail.name]: value })}
                    t={t}
                  />
                ) : (
                  <DetailValue detail={detail} started={started} t={t} />
                )}
                {/* Equipment that is missing, unclear or only on request. */}
                {!editing && Object.entries(detail.items).map(([kind, items]) =>
                  items.length > 0 && (
                    <div key={kind} className={`equipment-${kind}`}>
                      {t(`equipment_${kind}`)} {items.join(", ")}
                    </div>
                  ),
                )}
                {/* A change of a confirmed event: the value confirmed before. */}
                {detail.before !== null && !editing && (
                  <span className="muted"> ({t("detailBefore")} {detail.before === true ? t("yes") : detail.before === false ? t("no") : detail.before})</span>
                )}
                {detail.by_staff && !editing && <span className="by-staff">{t("byStaff")}</span>}
                {detail.accepted && !editing && <span className="by-staff">{t("acceptedByStaff")}</span>}
              </td>
            </tr>
          ))}
          <ValuesRow caseData={caseData} started={started} t={t} />
        </tbody>
      </table>
      {canEdit && !editing && (
        <div className="row">
          <span className="with-help">
            <button disabled={busy} onClick={startEditing}>
              {t("editDetails")}
            </button>
            <HelpIcon text={t("editDetailsHelp")} label={t("help")} />
          </span>
        </div>
      )}
      {/* In the form: a tick box per doubt staff can accept. */}
      {canEdit && editing && caseData.acceptable.length > 0 && (
        <div className="accept-list">
          <span className="with-help">
            <strong>{t("acceptTitle")}</strong>
            <HelpIcon text={t("acceptHelp")} label={t("help")} />
          </span>
          {caseData.acceptable.map((key) => {
            const risky = caseData.risky_accepts.includes(key);
            return (
              <label key={key} className={risky ? "accept-risky" : ""}>
                <input
                  type="checkbox"
                  checked={ticked.includes(key)}
                  onChange={(event) =>
                    setTicked(event.target.checked ? [...ticked, key] : ticked.filter((k) => k !== key))
                  }
                />{" "}
                {acceptLabel(key)}
                {risky && <strong> – {t("acceptTaken")}</strong>}
              </label>
            );
          })}
        </div>
      )}
      {canEdit && editing && (
        <div className="row">
          <span className="with-help">
            <button className="primary" disabled={busy} onClick={saveDetails}>
              {t("saveDetails")}
            </button>
            <HelpIcon text={t("saveDetailsHelp")} label={t("help")} />
          </span>
          <button onClick={() => setEditing(false)}>{t("cancel")}</button>
        </div>
      )}
      {caseData.sessions.length > 1 && <Sessions caseData={caseData} t={t} />}

      <h2>{t("checks")}</h2>
      {CHECKS.map((name) => {
        const check = caseData.checks[name];
        const key = `check:${name}_check`;
        return (
          <Check
            key={name}
            title={t(`check_${name}`)}
            label={check && t(check.skipped ? "check_skipped" : `check_${check.status}`)}
            labelClass={check && (check.skipped ? "check-skipped" : `check-${check.status}`)}
            check={check}
            more={name === "past_emails" && check && <PastEmails check={check} t={t} />}
            t={t}
            action={
              <>
                {name === "calendar" && (
                  <button className="link" onClick={() => setShowCalendar(!showCalendar)}>
                    {t(showCalendar ? "calendarHide" : "calendarShow")}
                  </button>
                )}
                {name === "calendar" && caseData.calendar_url && <CalendarLink url={caseData.calendar_url} t={t} />}
                {caseData.accepted.includes(key) && <span className="by-staff">{t("acceptedByStaff")}</span>}
              </>
            }
          >
            {name === "calendar" && showCalendar && (
              <CalendarPreview requestedDates={requestedDates} caseId={caseData.id} t={t} />
            )}
          </Check>
        );
      })}
    </>
  );
}

// A link that opens the Google calendar in a new browser tab.
function CalendarLink({ url, t }) {
  return (
    <a className="calendar-link" href={url} target="_blank" rel="noreferrer">
      {t("openGoogleCalendar")}
    </a>
  );
}

// One check: a head line (name, result, confidence) and the notes. The notes
// are cut to two lines until "Expand" is clicked.
//   check     the result from the API ({ notes, confidence, ... }), or null
//   action    an extra link in the head line (e.g. "Show calendar")
//   more      shown below the notes only after "Expand" (e.g. the past emails)
//   children  shown below the notes (e.g. the calendar)
function Check({ title, label, labelClass, check, action, more, children, t }) {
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
      {expanded && more}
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

// The row "Rules and values" in the details table: does the event fit the
// Kulturraum's rules and values? The result of the values check, coloured
// like a detail: green fits, amber unclear, red doesn't fit. Accepted by
// staff counts as fitting.
function ValuesRow({ caseData, started, t }) {
  const check = caseData.checks.values;
  const accepted = caseData.accepted.includes("check:values_check");
  let status = null;
  if (check && !check.skipped) {
    if (accepted || check.status === "ok") status = "confirmed";
    else if (check.status === "problem") status = "rejected";
    else status = "in_discussion";
  }
  const words = { confirmed: "valuesFit", rejected: "valuesProblem", in_discussion: "valuesUnclear" };
  return (
    <tr className={started && status ? `detail-${status}` : ""}>
      <th>{t("detail_values")}</th>
      <td>
        {status ? t(words[status]) : <span className="muted">–</span>}
        {accepted && <span className="by-staff">{t("acceptedByStaff")}</span>}
      </td>
    </tr>
  );
}

// One field of the "Edit details" form. The browser's own date and time
// fields give exactly the form the calendar needs (2027-01-30, 14:00);
// yes/no details are a choice; everything else is a short text.
function DetailInput({ detail, value, onChange, t }) {
  if (detail.yes_no) {
    return (
      <select value={String(value)} onChange={(event) => onChange(event.target.value === "true")}>
        <option value="true">{t("yes")}</option>
        <option value="false">{t("no")}</option>
      </select>
    );
  }
  const type = detail.name === "date" ? "date" : detail.name.endsWith("_time") ? "time" : "text";
  return (
    <input
      className="detail-input"
      type={type}
      value={value}
      onChange={(event) => onChange(event.target.value)}
    />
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
