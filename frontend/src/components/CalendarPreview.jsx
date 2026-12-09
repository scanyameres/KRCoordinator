// A small month view of the Kulturraum calendar, opened from the calendar
// check (see CaseInfo.jsx). It shows which days already have an event, marks
// the day the organiser asked for, and lists the events of the month below.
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
  const monthEvents = events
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

  const title = new Date(year, month, 1).toLocaleDateString(t("locale"), {
    month: "long",
    year: "numeric",
  });

  return (
    <div className="calendar">
      <div className="calendar-head">
        <button className="link" onClick={() => move(-1)}>
          ‹
        </button>
        <strong>{title}</strong>
        <button className="link" onClick={() => move(1)}>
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

      {monthEvents.length === 0 && <p className="muted">{t("calendarEmpty")}</p>}
      <ul className="calendar-events">
        {monthEvents.map((event, index) => (
          <li key={index} className={event.date === requestedDate ? "calendar-clash" : ""}>
            {Number(event.date.slice(8))}. · {event.start}–{event.end} · {event.title}
          </li>
        ))}
      </ul>
    </div>
  );
}
