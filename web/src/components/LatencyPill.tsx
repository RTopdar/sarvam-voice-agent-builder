// Latency value shown as a colour-coded chip against the response-gap budget.
import { RESPONSE_GAP_BUDGET_MS } from "../lib/constants";
import { StatusChip } from "./StatusChip";

/** Thresholds: under 60% of budget is fine, over budget is an error, in between warns. */
export function LatencyPill({ ms, budgetMs = RESPONSE_GAP_BUDGET_MS }: { ms: number | null; budgetMs?: number }) {
  if (ms == null) return <span className="num" aria-label="No data">-</span>;
  const tone = ms > budgetMs ? "error" : ms > budgetMs * 0.6 ? "warning" : "success";
  return <StatusChip tone={tone} label={`${Math.round(ms).toLocaleString("en-IN")} ms`} />;
}
