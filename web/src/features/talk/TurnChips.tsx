// Per-turn numbers shown under an agent reply (cost, gap, TTFT, tokens), and the "latest timings" cards on the talk page.
import { memo } from "react";
import { Box, Chip, Stack, Tooltip, Typography } from "@mui/material";
import { SectionCard } from "../../components/SectionCard";
import { StatCard } from "../../components/StatCard";
import { formatMs } from "../../lib/format";
import type { TurnLatency } from "../../types/api";
import type { TurnSummary } from "./transcriptReducer";

const TIPS = {
  cost: "Computed cost: what this turn cost in rupees, worked out from the model prices. \"price unknown\" means a price is missing on the Prices page.",
  gap: "Response gap: how long you waited after you stopped talking until the agent started speaking. Under 1 second feels natural.",
  ttft: "LLM TTFT: how long the AI took to start writing its answer. Lower is snappier.",
  tokens: "Tokens: small pieces of text the AI read (in), wrote (out) and used for private thinking (reasoning). More tokens cost more.",
};
const sum = (d: TurnSummary, key: string) => d.usage.reduce((n, u) => n + (u.units[key] ?? 0), 0);

function Pill({ label, tip }: { label: string; tip: string }) {
  return (
    <Tooltip title={tip}>
      <Chip component="li" size="small" variant="outlined" label={label} tabIndex={0} sx={{ fontVariantNumeric: "tabular-nums" }} />
    </Tooltip>
  );
}

/** Chips for one finished agent turn. Each chip has a tooltip that explains its number. */
export function TurnChips({ done }: { done: TurnSummary }) {
  const { latency: l } = done;
  return (
    <Stack component="ul" aria-label="Turn numbers" direction="row" sx={{ flexWrap: "wrap", gap: 1, listStyle: "none", p: 0, m: 0, mt: 1 }}>
      <Pill tip={TIPS.cost} label={done.cost_inr === null ? "price unknown" : `₹${done.cost_inr} computed`} />
      {l.gap_ms != null && <Pill tip={TIPS.gap} label={`gap ${formatMs(l.gap_ms)}`} />}
      {l.llm_ttft_ms != null && <Pill tip={TIPS.ttft} label={`LLM TTFT ${formatMs(l.llm_ttft_ms)}`} />}
      {done.usage.length > 0 && (
        <Pill tip={TIPS.tokens} label={`tokens ${sum(done, "input_tokens")} in / ${sum(done, "output_tokens")} out / ${sum(done, "reasoning_tokens")} reasoning`} />
      )}
    </Stack>
  );
}

/** The "Latest timings" cards. Memoised so they do not re-render on every streamed delta. */
export const LatencyStrip = memo(function LatencyStrip({ latest }: { latest: TurnLatency }) {
  const cell = (label: string, v: number | null | undefined, note: string) => (
    <StatCard label={label} value={v == null ? "—" : `${Math.round(v)}`} unit={v == null ? undefined : "ms"} footnote={note} />
  );
  return (
    <SectionCard title="Latest timings" description="Updates after every turn.">
      <Box sx={{ display: "grid", gap: 3, gridTemplateColumns: { xs: "1fr", sm: "repeat(3, 1fr)" } }}>
        {cell("Greeting", latest.greet_ms, "Time until the agent's first hello")}
        {cell("End of speech detected", latest.eos_ms, "How fast we noticed you stopped")}
        {cell("First reply sound", latest.gap_ms, "From you stopping to the agent's voice")}
      </Box>
    </SectionCard>
  );
});

/** Collapsible glossary of the turn numbers, using the same texts as the chip tooltips. */
export function NumbersHelp() {
  return (
    <Box component="details" sx={{ "& summary": { cursor: "pointer", fontWeight: 550, fontSize: 14 }, mt: 2 }}>
      <summary>What do these numbers mean?</summary>
      <Stack spacing={1} sx={{ mt: 2 }}>
        {Object.values(TIPS).map((t) => <Typography key={t} variant="body2" color="text.secondary">{t}</Typography>)}
      </Stack>
    </Box>
  );
}
