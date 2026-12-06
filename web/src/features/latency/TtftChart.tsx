import { Alert, Typography } from "@mui/material";
import { LineChart } from "@mui/x-charts/LineChart";
import { errorMessage } from "../../lib/apiError";
import { useLatencySeriesQuery } from "./latencyApi";

export function TtftChart({ modelId, days }: { modelId: string; days: number }) {
  const series = useLatencySeriesQuery({ model_id: modelId, days }, { skip: !modelId });
  if (!modelId) return null;
  if (series.isError) return <Alert severity="error">{errorMessage(series.error)}</Alert>;
  const points = series.data ?? [];
  if (series.data && points.length === 0) return <Typography color="text.secondary">No TTFT samples for {modelId} in this period.</Typography>;
  return (
    <>
    <Typography variant="caption" color="text.secondary">Chart covers all sources for this model; it ignores the Source filter.</Typography>
    <LineChart
      height={280}
      title={`TTFT per day for ${modelId}`}
      desc="Line chart of p50 and p95 time to first spoken word per day, in milliseconds."
      xAxis={[{ scaleType: "point", data: points.map((p) => p.day) }]}
      yAxis={[{ label: "ms" }]}
      series={[
        { label: "TTFT p50", data: points.map((p) => p.ttft_p50) },
        { label: "TTFT p95", data: points.map((p) => p.ttft_p95) },
      ]}
    />
    </>
  );
}
