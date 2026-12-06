import { Alert, Button, Card, CardContent, MenuItem, Stack, TextField, Typography } from "@mui/material";
import { useState } from "react";
import { errorMessage } from "../../lib/apiError";
import type { LatencyStats } from "../../types/api";
import { useListLatencyQuery } from "./latencyApi";
import { LatencyTable } from "./LatencyTable";
import { ProbeDialog } from "./ProbeDialog";
import { TtftChart } from "./TtftChart";

const STAGES = ["llm", "stt", "tts", "eos", "e2e"];
const DAYS = [1, 7, 30];
const nums = (xs: (number | null)[]) => xs.filter((x): x is number => x !== null);

function Stat({ label, value, red }: { label: string; value: string; red?: boolean }) {
  return (
    <Card variant="outlined" sx={{ flex: 1, ...(red && { borderColor: "error.main" }) }}>
      <CardContent>
        <Typography variant="caption" color="text.secondary">{label}</Typography>
        <Typography variant="h5" color={red ? "error" : undefined} data-over-budget={red ? "true" : undefined}>{value}</Typography>
      </CardContent>
    </Card>
  );
}

function Summary({ rows, gapRows }: { rows: LatencyStats[]; gapRows: LatencyStats[] }) {
  const p50 = nums(rows.map((r) => r.ttft_p50));
  const p90 = nums(rows.map((r) => r.ttft_p90));
  const e2e = gapRows.filter((r) => r.stage === "e2e");
  const gap = nums(e2e.map((r) => r.total_p90));
  const samples = rows.reduce((a, r) => a + r.n, 0);
  const ok = rows.reduce((a, r) => a + r.n * r.ok_rate, 0);
  const fmt = (xs: number[], pick: (...n: number[]) => number) => (xs.length ? `${pick(...xs)} ms` : "-");
  return (
    <Stack direction={{ xs: "column", md: "row" }} spacing={2}>
      <Stat label="Best TTFT p50" value={fmt(p50, Math.min)} />
      <Stat label="Worst TTFT p90" value={fmt(p90, Math.max)} />
      <Stat
        label="Response gap p90 (e2e)"
        value={gap.length ? `${Math.max(...gap)} ms${e2e.some((r) => r.over_budget) ? " (over budget)" : ""}` : "no live data yet"}
        red={e2e.some((r) => r.over_budget)}
      />
      <Stat label="Overall OK rate" value={samples ? `${Math.round((ok / samples) * 100)}%` : "-"} />
    </Stack>
  );
}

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
    <Stack spacing={2}>
      <Stack direction="row" sx={{ alignItems: "center" }}>
        <Typography variant="h4" component="h1" sx={{ flexGrow: 1 }}>Latency</Typography>
        <Button variant="contained" onClick={() => setProbing(true)}>Run probe</Button>
      </Stack>
      <Typography variant="body2" color="text.secondary">
        Measured on this deployment; not vendor-advertised numbers. TTFT is time to the first spoken word (reasoning tokens excluded).
      </Typography>
      <Stack direction="row" spacing={2}>
        <TextField select size="small" label="Source" value={source} onChange={(e) => setSource(e.target.value)} sx={{ minWidth: 140 }}>
          <MenuItem value="">All</MenuItem><MenuItem value="probe">probe</MenuItem><MenuItem value="live">live</MenuItem>
        </TextField>
        <TextField select size="small" label="Stage" value={stage} onChange={(e) => setStage(e.target.value)} sx={{ minWidth: 140 }}>
          <MenuItem value="">All</MenuItem>
          {STAGES.map((s) => <MenuItem key={s} value={s}>{s}</MenuItem>)}
        </TextField>
        <TextField select size="small" label="Days" value={days} onChange={(e) => setDays(Number(e.target.value))} sx={{ minWidth: 100 }}>
          {DAYS.map((d) => <MenuItem key={d} value={d}>{d}</MenuItem>)}
        </TextField>
      </Stack>
      {latency.isError && <Alert severity="error">{errorMessage(latency.error)}</Alert>}
      {latency.data && rows.length === 0 ? (
        <Alert severity="info">
          No samples yet. Live conversation data appears once voice calls run (plans 2-3); run a probe to get measured numbers now.
        </Alert>
      ) : latency.data && (
        <>
          <Summary rows={rows} gapRows={gap.data ?? []} />
          <LatencyTable rows={rows} />
          <Stack spacing={1}>
            <TextField select size="small" label="Chart model" value={shown} onChange={(e) => setChartModel(e.target.value)} sx={{ maxWidth: 320 }}>
              {modelIds.map((m) => <MenuItem key={m} value={m}>{m}</MenuItem>)}
            </TextField>
            <TtftChart modelId={shown} days={days} />
          </Stack>
        </>
      )}
      {probing && <ProbeDialog onClose={() => setProbing(false)} />}
    </Stack>
  );
}
