// Right column: what the assistant knows about the case.
//   - the event details, with the mandatory ones that are still missing marked
//   - the results of the three checks, and a warning if sources disagree
//   - the trail of steps taken so far

const CHECKS = ["values", "calendar", "infrastructure"];

export default function CaseInfo({ caseData, t }) {
  if (!caseData) return <section className="panel" />;

  const started = caseData.steps.length > 0;

  return (
    <section className="panel">
      <h2>{t("details")}</h2>
      {!started && <p className="muted">{t("notStarted")}</p>}
      <table className="details">
        <tbody>
          {caseData.details.map((detail) => (
            <tr key={detail.name}>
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
          <div key={name} className="check">
            <div className="check-head">
              <strong>{t(`check_${name}`)}</strong>
              {check && (
                <span className={`status check-${check.status}`}>{t(`check_${check.status}`)}</span>
              )}
              {check && (
                <span className="muted">
                  {t("confidence")} {Math.round(check.confidence * 100)}%
                </span>
              )}
            </div>
            <p className={check ? "" : "muted"}>{check ? check.notes : "–"}</p>
          </div>
        );
      })}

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

// One value in the details table: the value, or a "missing" / "optional" mark.
function DetailValue({ detail, started, t }) {
  if (detail.value === null) {
    if (!detail.mandatory) return <span className="muted">{t("optional")}</span>;
    if (!started) return <span className="muted">–</span>;
    return <span className="flag flag-missing">{t("missing")}</span>;
  }
  if (detail.value === true) return t("yes");
  if (detail.value === false) return t("no");
  return detail.value;
}
