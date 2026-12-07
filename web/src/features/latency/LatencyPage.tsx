// Latency dashboard: summary tiles, filters, the response-gap breakdown, the stats table, a TTFT chart, and the probe dialog.
import Speed from "@mui/icons-material/Speed";
import { Alert, Box, Button, MenuItem, Stack, TextField, ToggleButton, ToggleButtonGroup } from "@mui/material";
import { useState } from "react";
import { CardSkeleton } from "../../components/Skeletons";
import { EmptyState } from "../../components/EmptyState";
import { PageHeader } from "../../components/PageHeader";
import { StatCard } from "../../components/StatCard";
import { errorMessage } from "../../lib/apiError";
import type { LatencyStats } from "../../types/api";
import { useListLatencyQuery } from "./latencyApi";
import { LatencyTable } from "./LatencyTable";
import { GapBreakdownCard } from "./GapBreakdownCard";
import { HealthSummary } from "./HealthSummary";
import { ProbeDialog } from "./ProbeDialog";
import { TtftChart } from "./TtftChart";

const STAGES = ["llm", "stt", "tts", "eos", "e2e", "greet"];
const DAYS = [1, 7, 30];
const nums = (xs: (number | null)[]) => xs.filter((x): x is number => x !== null);

function Summary({ rows, gapRows, loading }: { rows: LatencyStats[]; gapRows: LatencyStats[]; loading?: boolean }) {
  const p50 = nums(rows.map((r) => r.ttft_p50));
  const p90 = nums(rows.map((r) => r.ttft_p90));
  const e2e = gapRows.filter((r) => r.stage === "e2e");
  const first = nums(e2e.map((r) => r.first_turn?.p90 ?? null));
  const later = nums(e2e.map((r) => r.later_turns?.p90 ?? null));
  const samples = rows.reduce((a, r) => a + r.n, 0);
  const ok = rows.reduce((a, r) => a + r.n * r.ok_rate, 0);
  const ms = (xs: number[], pick: (...n: number[]) => number) => ({ value: xs.length ? String(pick(...xs)) : "-", unit: xs.length ? "ms" : undefined });
  const over = e2e.some((r) => r.over_budget);
  const gapValue = (xs: number[]) => (xs.length ? ms(xs, Math.max) : { value: "No data yet" });
  return (
    <Box sx={{ display: "grid", gridTemplateColumns: "repeat(auto-fit, minmax(220px, 1fr))", gap: 4 }}>
      <StatCard loading={loading} label="Best TTFT p50" {...ms(p50, Math.min)} />
      <StatCard loading={loading} label="Worst TTFT p90" {...ms(p90, Math.max)} />
      <StatCard loading={loading} label="First reply gap p90" {...gapValue(first)} footnote={first.length ? "Not part of the budget check" : undefined} />
      <StatCard loading={loading} label="Later replies gap p90" {...gapValue(later)} tone={over ? "error" : "default"}
        footnote={later.length && !over ? "Within budget" : undefined} data-over-budget={over ? "true" : undefined} />
      <StatCard loading={loading} label="Overall OK rate" value={samples ? `${Math.round((ok / samples) * 100)}%` : "-"} />
    </Box>
  );
}

/** Route element for the latency dashboard. Filters narrow the table and chart; the response-gap tiles always query stage e2e. */
export default function LatencyPage() {
  const [source, setSource] = useState("");
  const [stage, setStage] = useState("");
  const [days, setDays] = useState(7);
  const [probing, setProbing] = useState(false);
  const [chartModel, setChartModel] = useState("");
  const latency = useListLatencyQuery({ source, stage, days });
  // The response-gap card ignores the stage filter, so filtering to llm does not blank it.
  const gap = useListLatencyQuery({ source, stage: "e2e", days });
  const rows = latency.data ?? [];
  const modelIds = [...new Set(rows.map((r) => r.model_id))];
  const shown = modelIds.includes(chartModel) ? chartModel : (modelIds[0] ?? "");

  return (
    <Box>
      <PageHeader title="Latency" actions={<Button variant="contained" onClick={() => setProbing(true)}>Run probe</Button>}
        description="Measured on this deployment; not vendor-advertised numbers. TTFT is time to the first spoken word (reasoning tokens excluded)." />
      <Stack spacing={6}>
        <HealthSummary days={days} />
        <Stack direction="row" spacing={2} useFlexGap sx={{ flexWrap: "wrap", alignItems: "center" }}>
          <TextField select label="Source" value={source} onChange={(e) => setSource(e.target.value)} sx={{ minWidth: 140 }}>
            <MenuItem value="">All</MenuItem><MenuItem value="probe">probe</MenuItem><MenuItem value="live">live</MenuItem>
          </TextField>
          <TextField select label="Stage" value={stage} onChange={(e) => setStage(e.target.value)} sx={{ minWidth: 140 }}>
            <MenuItem value="">All</MenuItem>
            {STAGES.map((s) => <MenuItem key={s} value={s}>{s}</MenuItem>)}
          </TextField>
          <ToggleButtonGroup exclusive size="small" aria-label="Days" value={days} onChange={(_, v: number | null) => v && setDays(v)}>
            {DAYS.map((d) => <ToggleButton key={d} value={d} aria-label={`Last ${d} ${d === 1 ? "day" : "days"}`} sx={{ px: 3 }}>{d}d</ToggleButton>)}
          </ToggleButtonGroup>
        </Stack>
        {latency.isError && <Alert severity="error">{errorMessage(latency.error)}</Alert>}
        {latency.isLoading && <><Summary rows={[]} gapRows={[]} loading /><CardSkeleton rows={2} /></>}
        {latency.data && rows.length === 0 ? (
          <EmptyState icon={<Speed />} title="No latency samples yet"
            body="Live conversation data appears once voice calls run (plans 2-3); run a probe to get measured numbers now." />
        ) : latency.data && (
          <>
            <Summary rows={rows} gapRows={gap.data ?? []} />
            <GapBreakdownCard days={days} />
            <LatencyTable rows={rows} />
            <Stack spacing={2}>
              <TextField select label="Chart model" value={shown} onChange={(e) => setChartModel(e.target.value)} sx={{ maxWidth: 320 }}>
                {modelIds.map((m) => <MenuItem key={m} value={m}>{m}</MenuItem>)}
              </TextField>
              <TtftChart modelId={shown} days={days} budgetMs={rows.find((r) => r.budget_ms)?.budget_ms ?? undefined} />
            </Stack>
          </>
        )}
      </Stack>
      {probing && <ProbeDialog onClose={() => setProbing(false)} />}
    </Box>
  );
}
