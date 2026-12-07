// Per-step latency breakdown from live calls. It renders nothing until live samples exist.
import ErrorOutline from "@mui/icons-material/ErrorOutline";
import { Paper, Table, TableBody, TableCell, TableHead, TableRow, Typography } from "@mui/material";
import { StatusChip } from "../../components/StatusChip";
import { formatMs } from "../../lib/format";
import { busiest, gapBudget } from "./HealthSummary";
import { useListLatencyQuery } from "./latencyApi";

const STAGES = [
  { stage: "greet", label: "First response after call start" },
  { stage: "eos", label: "Time to detect you stopped talking" },
  { stage: "stt", label: "Speech to text" },
  { stage: "llm", label: "LLM first word (TTFT)" },
  { stage: "tts", label: "Voice first sound (TTFB)" },
  { stage: "e2e", gap: "first_turn" as const, label: "First reply (response gap)" },
  { stage: "e2e", gap: "later_turns" as const, label: "Later replies (response gap)" },
];
const ms = (v: number | null | undefined) => formatMs(v, "no data yet");

/** Rendered only when live rows exist; per-stage p50/p90 from the existing live stats, no new route. */
export function GapBreakdownCard({ days }: { days: number }) {
  const { data } = useListLatencyQuery({ source: "live", stage: "", days });
  if (!data?.length) return null;
  return (
    <Paper variant="outlined" sx={{ p: 4 }}>
      <Typography variant="h3" component="h2" sx={{ mb: 1 }}>Where the response gap goes</Typography>
      <Typography variant="body2" color="text.secondary" sx={{ mb: 2 }}>Real calls, busiest model per step. Typical = p50, slower calls = p90. Interrupted turns record no timing.</Typography>
      <Table size="small" aria-label="Response gap breakdown">
        <TableHead><TableRow><TableCell>Step</TableCell><TableCell align="right" className="num">Typical (p50)</TableCell><TableCell align="right" className="num">Slower calls (p90)</TableCell></TableRow></TableHead>
        <TableBody>
          {STAGES.map(({ stage, label, gap }) => {
            const r = busiest(data, stage);
            const ttft = stage === "llm";
            const over = gap === "later_turns" && r?.over_budget === true;
            const total = gap ? r?.[gap] : { p50: r?.total_p50, p90: r?.total_p90 };
            return (
              <TableRow key={label} data-over-budget={over || undefined}>
                <TableCell>{label}</TableCell>
                <TableCell align="right" className="num">{ms(ttft ? r?.ttft_p50 : total?.p50)}</TableCell>
                <TableCell align="right" className="num">{ms(ttft ? r?.ttft_p90 : total?.p90)}{over && <> <StatusChip tone="error" label={`Over ${gapBudget(r) / 1000} s budget`} icon={<ErrorOutline />} /></>}</TableCell>
              </TableRow>
            );
          })}
        </TableBody>
      </Table>
    </Paper>
  );
}
