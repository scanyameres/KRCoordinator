// Shown for an email that has not been worked on yet. Before the volunteer
// starts a new case, the assistant checks whether the email continues an
// open case (an organiser may write a new email instead of answering).
// (see backend/app/planning/matching.py). What is shown depends on the answer:
//
//   looks like a follow-up   a warning with the suggested case; the volunteer
//                            can pick another case, or start a new one
//   looks like a new email   only the start button. A small link shows the
//                            list of open cases on demand, nothing selected.

import { useEffect, useState } from "react";
import { api } from "../api.js";

export default function RelatedCase({ email, onStart, onAttach, busy, t }) {
  const [match, setMatch] = useState(null); // the assistant's suggestion
  const [failed, setFailed] = useState(false);
  const [chosen, setChosen] = useState(""); // the case picked in the list
  const [showList, setShowList] = useState(false); // list asked for by the volunteer

  // Ask once per email (not at every refresh of the page).
  useEffect(() => {
    let cancelled = false;
    setMatch(null);
    setFailed(false);
    setShowList(false);
    setChosen("");
    api
      .related(email.id)
      .then((result) => {
        if (cancelled) return;
        setMatch(result);
        setChosen(result.case_id ?? ""); // only a suggested case is pre-selected
      })
      .catch(() => !cancelled && setFailed(true));
    return () => {
      cancelled = true;
    };
  }, [email.id]);

  const suggested = match?.cases.find((c) => c.id === match.case_id);

  const startButton = (
    <button className={suggested ? "" : "primary"} disabled={busy || (!match && !failed)} onClick={onStart}>
      {t(suggested ? "startNew" : "start")}
    </button>
  );

  // The list of open cases with the button that adds the email to one of them.
  const caseList = match && (
    <div className="row">
      <select value={chosen} onChange={(event) => setChosen(event.target.value)}>
        <option value="" disabled>
          {t("chooseCase")}
        </option>
        {match.cases.map((c) => (
          <option key={c.id} value={c.id}>
            {c.subject} ({t(`status_${c.status}`)})
          </option>
        ))}
      </select>
      <button className={suggested ? "primary" : ""} disabled={busy || !chosen} onClick={() => onAttach(chosen)}>
        {t("addToCase")}
      </button>
    </div>
  );

  if (failed) {
    return (
      <div className="box">
        <p className="muted">{t("relatedFailed")}</p>
        {startButton}
      </div>
    );
  }
  if (!match) return <div className="banner banner-working">{t("relatedChecking")}</div>;

  // A follow-up: warn, and offer the suggested case first.
  if (suggested) {
    return (
      <div className="box box-warning">
        <h3>{t("relatedFound")}</h3>
        <p>
          <strong>{suggested.subject}</strong>{" "}
          <span className="muted">
            ({t("confidence")} {Math.round(match.confidence * 100)}%)
          </span>
        </p>
        <p className="muted">{match.reason}</p>
        {caseList}
        <div className="row">{startButton}</div>
      </div>
    );
  }

  // A new conversation: just start. The list of cases only on demand.
  return (
    <div>
      <div className="row row-baseline">
        {startButton}
        {match.cases.length > 0 && !showList && (
          <button className="link" onClick={() => setShowList(true)}>
            {t("linkToCase")}
          </button>
        )}
      </div>
      {showList && caseList}
    </div>
  );
}
