// A small month view of the Kulturraum calendar, opened from the calendar
// check (see CaseInfo.jsx). It shows which days already have an event, marks
// the day the organiser asked for, and lists the events of the month below.
//
// "Edit" turns the events of the month into input fields. While editing, the
// component works on its own copy (`rows`); nothing is stored until "Save".
//
// Dates are handled as text in the form "YYYY-MM-DD", the same form the API
// and the event details use.

import { useEffect, useState } from "react";
import { api } from "../api.js";

// "2027-01" for a year and a month (0 = January).
function monthKey(year, month) {
  return `${year}-${String(month + 1).padStart(2, "0")}`;
}

export default function CalendarPreview({ requestedDate, t }) {
  const [events, setEvents] = useState(null); // null while loading
  const [failed, setFailed] = useState(false);
  const [rows, setRows] = useState(null); // the month's events being edited; null = not editing
  const [error, setError] = useState("");

  // The month shown: the requested date's month, or the current month.
  const start = requestedDate ? new Date(requestedDate + "T00:00") : new Date();
  const [year, setYear] = useState(start.getFullYear());
  const [month, setMonth] = useState(start.getMonth());

  // Fetch the events once, when the preview opens.
  useEffect(() => {
    api.calendar().then(setEvents).catch(() => setFailed(true));
  }, []);

  if (failed) return <p className="muted">{t("calendarFailed")}</p>;
  if (!events) return <p className="muted">…</p>;

  // Move one month back (-1) or forward (+1). Date() handles the year change.
  function move(step) {
    const next = new Date(year, month + step, 1);
    setYear(next.getFullYear());
    setMonth(next.getMonth());
  }

  const key = monthKey(year, month);
  // While editing, the grid and the list show the copy being edited.
  const monthEvents = (rows || events)
    .filter((event) => event.date.startsWith(key))
    .sort((a, b) => (a.date + a.start).localeCompare(b.date + b.start));
  const busyDays = new Set(monthEvents.map((event) => event.date));

  // The cells of the grid: empty ones before the 1st (weeks start on Monday),
  // then one per day.
  const emptyCells = (new Date(year, month, 1).getDay() + 6) % 7;
  const daysInMonth = new Date(year, month + 1, 0).getDate();
  const cells = [
    ...Array(emptyCells).fill(null),
    ...Array.from({ length: daysInMonth }, (_, index) => index + 1),
  ];

  // Change one field of one row.
  function change(index, field, value) {
    setRows(rows.map((row, i) => (i === index ? { ...row, [field]: value } : row)));
  }

  function addRow() {
    const inThisMonth = requestedDate && requestedDate.startsWith(key);
    const date = inThisMonth ? requestedDate : `${key}-01`;
    setRows([...rows, { date, start: "19:00", end: "21:00", title: "" }]);
  }

  // Store the calendar: the other months as they are, plus the edited rows.
  async function save() {
    const others = events.filter((event) => !event.date.startsWith(key));
    try {
      await api.saveCalendar([...others, ...rows]);
      setEvents(await api.calendar());
      setRows(null);
      setError("");
    } catch (problem) {
      setError(problem.message);
    }
  }

  const complete = rows && rows.every((row) => row.date && row.start && row.end && row.title.trim());

  const title = new Date(year, month, 1).toLocaleDateString(t("locale"), {
    month: "long",
    year: "numeric",
  });

  return (
    <div className="calendar">
      <div className="calendar-head">
        {/* No changing of month while editing: the rows belong to this month. */}
        <button className="link" disabled={Boolean(rows)} onClick={() => move(-1)}>
          ‹
        </button>
        <strong>{title}</strong>
        <button className="link" disabled={Boolean(rows)} onClick={() => move(1)}>
          ›
        </button>
      </div>

      <div className="calendar-grid">
        {t("weekdays").split(" ").map((day) => (
          <span key={day} className="calendar-weekday">
            {day}
          </span>
        ))}
        {cells.map((day, index) => {
          if (day === null) return <span key={index} />;
          const date = `${key}-${String(day).padStart(2, "0")}`;
          let className = "calendar-day";
          if (busyDays.has(date)) className += " calendar-busy";
          if (date === requestedDate) className += " calendar-requested";
          return (
            <span key={index} className={className}>
              {day}
            </span>
          );
        })}
      </div>

      <p className="detail-legend">
        <i className="dot calendar-busy" /> {t("calendarBusy")}
        {requestedDate && (
          <>
            <i className="dot calendar-requested" /> {t("calendarRequested")}
          </>
        )}
      </p>

      {rows ? (
        <>
          {rows.map((row, index) => (
            <div key={index} className="edit-row">
              <div className="edit-line">
                <input
                  type="date"
                  value={row.date}
                  onChange={(event) => change(index, "date", event.target.value)}
                />
                <input
                  type="time"
                  value={row.start}
                  onChange={(event) => change(index, "start", event.target.value)}
                />
                <input
                  type="time"
                  value={row.end}
                  onChange={(event) => change(index, "end", event.target.value)}
                />
              </div>
              <div className="edit-line">
                <input
                  type="text"
                  value={row.title}
                  placeholder={t("eventTitle")}
                  onChange={(event) => change(index, "title", event.target.value)}
                />
                <button className="link" onClick={() => setRows(rows.filter((_, i) => i !== index))}>
                  {t("remove")}
                </button>
              </div>
            </div>
          ))}
          <button className="link" onClick={addRow}>
            {t("addEntry")}
          </button>
          {error && <p className="banner banner-error">{error}</p>}
          <div className="row">
            <button className="primary" disabled={!complete} onClick={save}>
              {t("save")}
            </button>
            <button onClick={() => { setRows(null); setError(""); }}>{t("cancel")}</button>
          </div>
        </>
      ) : (
        <>
          {monthEvents.length === 0 && <p className="muted">{t("calendarEmpty")}</p>}
          <ul className="calendar-events">
            {monthEvents.map((event, index) => (
              <li key={index} className={event.date === requestedDate ? "calendar-clash" : ""}>
                {Number(event.date.slice(8))}. · {event.start}–{event.end} · {event.title}
              </li>
            ))}
          </ul>
          <button className="link" onClick={() => setRows(monthEvents.map((event) => ({ ...event })))}>
            {t("edit")}
          </button>
        </>
      )}
    </div>
  );
}
