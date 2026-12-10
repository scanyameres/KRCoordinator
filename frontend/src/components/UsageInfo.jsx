// One short line in the header: what the AI models cost today, the daily
// limit, and the tokens used, e.g. "Today: $0.03 of $1.00 · 4,300 tokens".
// It turns red when the limit is reached; the assistant then refuses new
// work until the next day (see backend/app/usage.py).
//
// `usage` comes from GET /api/usage:
//   { calls, input_tokens, output_tokens, cost, limit, limit_reached }

export default function UsageInfo({ usage, language, t }) {
  if (!usage) return null; // not fetched yet

  const tokens = usage.input_tokens + usage.output_tokens;
  return (
    <span
      className={usage.limit_reached ? "usage usage-reached" : "usage muted"}
      title={t(usage.limit_reached ? "usageLimitReached" : "usageHint")}
    >
      {t("usageToday")} ${usage.cost.toFixed(2)} {t("usageOf")} ${usage.limit.toFixed(2)} ·{" "}
      {tokens.toLocaleString(language)} {t("usageTokens")}
    </span>
  );
}
