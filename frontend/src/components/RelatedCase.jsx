// Shown for an email that has not been worked on yet. Before the volunteer
// starts a new case, the assistant checks whether the email continues an
// open case (an organiser may write a new email instead of answering).
// The answer is only a suggestion: the volunteer picks the case, or starts a
// new one (see backend/app/planning/matching.py).

import { useEffect, useState } from "react";
import { api } from "../api.js";

export default function RelatedCase({ email, onStart, onAttach, busy, t }) {
  const [match, setMatch] = useState(null); // the assistant's suggestion
  const [failed, setFailed] = useState(false);
  const [chosen, setChosen] = useState(""); // the case picked in the list

  // Ask once per email (not at every refresh of the page).
  useEffect(() => {
    let cancelled = false;
    setMatch(null);
    setFailed(false);
    api
      .related(email.id)
      .then((result) => {
        if (cancelled) return;
        setMatch(result);
        setChosen(result.case_id ?? result.cases[0]?.id ?? "");
      })
      .catch(() => !cancelled && setFailed(true));
    return () => {
      cancelled = true;
    };
  }, [email.id]);

  const startButton = (
    <button className={match?.case_id ? "" : "primary"} disabled={busy || (!match && !failed)} onClick={onStart}>
      {t("startNew")}
    </button>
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
  if (match.cases.length === 0) return <div className="row">{startButton}</div>;

  const suggested = match.cases.find((c) => c.id === match.case_id);

  return (
    <div className={suggested ? "box box-warning" : "box"}>
      <h3>{suggested ? t("relatedFound") : t("relatedNone")}</h3>
      {suggested && (
        <p>
          <strong>{suggested.subject}</strong>{" "}
          <span className="muted">
            ({t("confidence")} {Math.round(match.confidence * 100)}%)
          </span>
        </p>
      )}
      <p className="muted">{match.reason}</p>

      <div className="row">
        <select value={chosen} onChange={(event) => setChosen(event.target.value)}>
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
      <div className="row">{startButton}</div>
    </div>
  );
}
