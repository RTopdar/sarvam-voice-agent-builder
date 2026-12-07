// TTFT-per-day chart for one model: p50 and p95 lines, the response-gap budget as a reference line, and a table view.
import { Alert, Box, Button, Paper, Table, TableBody, TableCell, TableContainer, TableHead, TableRow, Typography } from "@mui/material";
import { ChartsReferenceLine } from "@mui/x-charts/ChartsReferenceLine";
import { LineChart } from "@mui/x-charts/LineChart";
import { useState } from "react";
import { errorMessage } from "../../lib/apiError";
import { useChartColors } from "../../lib/chartColors";
import { RESPONSE_GAP_BUDGET_MS, MONO_FONT } from "../../lib/constants";
import { useLatencySeriesQuery } from "./latencyApi";

/** Daily TTFT p50 and p95 for one model. Renders nothing until a model is chosen. */
export function TtftChart({ modelId, days, budgetMs = RESPONSE_GAP_BUDGET_MS }: { modelId: string; days: number; budgetMs?: number }) {
  const series = useLatencySeriesQuery({ model_id: modelId, days }, { skip: !modelId });
  const colors = useChartColors();
  const [asTable, setAsTable] = useState(false);
  if (!modelId) return null;
  if (series.isError) return <Alert severity="error">{errorMessage(series.error)}</Alert>;
  const points = series.data ?? [];
  if (series.data && points.length === 0) return <Typography color="text.secondary">No TTFT samples for {modelId} in this period.</Typography>;
  const top = Math.max(budgetMs, ...points.map((p) => p.ttft_p95 ?? 0)) * 1.1;
  return (
    <Paper variant="outlined" sx={{ p: 4 }}>
      <Box sx={{ display: "flex", alignItems: "flex-start", gap: 2 }}>
        <Box sx={{ flexGrow: 1 }}>
          <Typography variant="h3" component="h2">TTFT per day</Typography>
          <Typography variant="caption" color="text.secondary" sx={{ fontFamily: MONO_FONT }}>{modelId}</Typography>
        </Box>
        <Button size="small" aria-pressed={asTable} onClick={() => setAsTable((v) => !v)}>{asTable ? "Show as chart" : "Show as table"}</Button>
      </Box>
      <Typography variant="caption" color="text.secondary" component="p">Chart covers all sources for this model; it ignores the Source filter.</Typography>
      {asTable ? (
        <TableContainer sx={{ mt: 3 }}>
          <Table size="small" aria-label="TTFT per day">
            <TableHead><TableRow><TableCell>Day</TableCell><TableCell align="right">TTFT p50 (ms)</TableCell><TableCell align="right">TTFT p95 (ms)</TableCell><TableCell align="right">n</TableCell></TableRow></TableHead>
            <TableBody>
              {points.map((p) => (
                <TableRow key={p.day}><TableCell>{p.day}</TableCell><TableCell align="right">{p.ttft_p50 ?? "-"}</TableCell><TableCell align="right">{p.ttft_p95 ?? "-"}</TableCell><TableCell align="right">{p.n}</TableCell></TableRow>
              ))}
            </TableBody>
          </Table>
        </TableContainer>
      ) : (
        <LineChart
          height={280}
          title={`TTFT per day for ${modelId}`}
          desc="Line chart of p50 and p95 time to first spoken word per day, in milliseconds, with the response-gap budget as a dashed line."
          colors={[colors[0]!, colors[1]!]}
          grid={{ horizontal: true }}
          xAxis={[{ scaleType: "point", data: points.map((p) => p.day) }]}
          yAxis={[{ label: "ms", min: 0, max: top }]}
          series={[
            { label: "TTFT p50", data: points.map((p) => p.ttft_p50), showMark: false },
            { label: "TTFT p95", data: points.map((p) => p.ttft_p95), showMark: false },
          ]}
          slotProps={{ legend: { position: { vertical: "top", horizontal: "start" } } }}
        >
          <ChartsReferenceLine y={budgetMs} label={`Budget ${budgetMs.toLocaleString("en-US")} ms`}
            lineStyle={{ stroke: "var(--mui-palette-error-main)", strokeDasharray: "6 4", strokeWidth: 1.5 }}
            labelStyle={{ fill: "var(--mui-palette-error-main)", fontSize: 12 }} />
        </LineChart>
      )}
    </Paper>
  );
}
