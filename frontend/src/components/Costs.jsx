// One costs box on the admin page: what the AI models cost in one period
// (today, the last 7 days, or in total), and who caused it. A foldable box
// like the status next to it; the total stays visible when it is folded.
//
//   ▸ Costs today   $0.0312 of $1.00
//     14 calls · 21,300 tokens in · 2,900 tokens out
//     Step             Model                 Calls   In      Out    Cost
//     check_calendar   openai/gpt-4o-mini    4       9,800   1,200  $0.0150
//     ...
//
// A "step" is a node of the graph, or one of the few callers outside it
// (e.g. related_case, past_emails_search); the backend decides the name
// (backend/app/usage.py).
//
// Only today's numbers carry the daily limit (`usage.limit`): that box shows
// "of $1.00", and turns into a warning when the limit is reached (the
// assistant then refuses new work until the next day). The other periods
// have no limit, so their boxes show only the amount.
//
// `usage` is one period from GET /api/usage:
//   { calls, input_tokens, output_tokens, cost,
//     limit, limit_reached,                        only for today
//     since,                     only for the total: first day with a call
//     breakdown: [{ source, model, calls, input_tokens, output_tokens, cost,
//                   calls_without_cost }] }     most expensive row first

// Costs are small, so they are shown with four digits after the point; an
// even smaller cost (an embedding call) is shown as "< $0.0001", not as zero.
const dollars = (amount) =>
  amount > 0 && amount < 0.00005 ? "< $0.0001" : "$" + amount.toFixed(4);

export default function Costs({ usage, title, language, t }) {
  if (!usage) return null; // not fetched yet

  const number = (value) => value.toLocaleString(language); // 21300 -> "21,300" or "21.300"
  const hasLimit = usage.limit !== undefined; // only today's box
  // Rows where the model's answer did not say what a call cost (counted as $0).
  const incomplete = usage.breakdown.some((row) => row.calls_without_cost > 0);

  return (
    <details className={usage.limit_reached ? "node-card costs costs-reached" : "node-card costs"}>
      <summary>
        <strong>{title}</strong>
        <span className="costs-total">
          {dollars(usage.cost)}
          {hasLimit && ` ${t("costsOf")} $${usage.limit.toFixed(2)}`}
        </span>
        {usage.limit_reached && <span className="flag flag-missing">{t("costsLimitFlag")}</span>}
      </summary>

      {usage.limit_reached && <p className="banner banner-error">{t("costsLimitReached")}</p>}
      <p className="muted">
        {number(usage.calls)} {t("costsCalls")} · {number(usage.input_tokens)} {t("costsTokensIn")} ·{" "}
        {number(usage.output_tokens)} {t("costsTokensOut")}
      </p>

      {usage.breakdown.length === 0 ? (
        <p className="muted">{t("costsNone")}</p>
      ) : (
        <table className="costs-table">
          <thead>
            <tr>
              <th>{t("costsStep")}</th>
              <th>{t("costsModel")}</th>
              <th className="costs-number">{t("costsCallsHead")}</th>
              <th className="costs-number">{t("costsIn")}</th>
              <th className="costs-number">{t("costsOut")}</th>
              <th className="costs-number">{t("costsCost")}</th>
            </tr>
          </thead>
          <tbody>
            {usage.breakdown.map((row) => (
              <tr key={row.source + " " + row.model}>
                <td>
                  <code>{row.source}</code>
                </td>
                <td>{row.model || "—"}</td>
                <td className="costs-number">{number(row.calls)}</td>
                <td className="costs-number">{number(row.input_tokens)}</td>
                <td className="costs-number">{number(row.output_tokens)}</td>
                <td className="costs-number">
                  {dollars(row.cost)}
                  {row.calls_without_cost > 0 && "*"}
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      )}
      {incomplete && <p className="muted">* {t("costsIncomplete")}</p>}
      <p className="muted">{t("costsNote")}</p>
    </details>
  );
}
