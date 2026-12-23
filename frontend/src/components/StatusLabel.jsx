// The status of a case as small coloured labels, used in the email list and
// at the top of the case.
//
// Two things are shown:
//   - where the conversation stands (`status`: new, waiting for review, reply
//     sent, ...);
//   - the overall status of the event (`eventStatus`), once it is in the
//     calendar: "event confirmed", or "confirmed by staff" when a volunteer
//     said "confirm it" although a check still had doubts; "event cancelled"
//     after the organiser cancelled and we confirmed it.
// Right after the confirmation is sent, both say the same thing, so only the
// event label is shown. When the organiser writes again, the conversation
// label changes (e.g. "waiting for review") and the event label stays.

export default function StatusLabel({ status, eventStatus, t }) {
  const showStatus = !(eventStatus && ["event_confirmed", "event_cancelled"].includes(status));
  return (
    <>
      {showStatus && <span className={`status status-${status}`}>{t(`status_${status}`)}</span>}
      {eventStatus && (
        <span className={`status status-event_${eventStatus === "cancelled" ? "cancelled" : "confirmed"}`}>{t(`event_${eventStatus}`)}</span>
      )}
    </>
  );
}
