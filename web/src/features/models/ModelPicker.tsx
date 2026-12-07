// Model picker table: catalog data, prices and measured latency side by side. The saved model is a radio row, and cheapest and fastest are tagged.
import { Alert, Box, Button, Radio, Tooltip, Typography } from "@mui/material";
import { DataTable, type Column } from "../../components/DataTable";
import { LatencyPill } from "../../components/LatencyPill";
import { StatusChip } from "../../components/StatusChip";
import { errorMessage } from "../../lib/apiError";
import { perMillion } from "../../lib/format";
import type { LatencyStats, ModelOption } from "../../types/api";
import { useListLatencyQuery, useRunProbesMutation } from "../latency/latencyApi";
import { useListModelsQuery } from "./modelsApi";
import { MONO_FONT } from "../../lib/constants";

const PICKER_STATS = { source: "probe", stage: "llm", days: 7 };
const PICKER_PROBE_RUNS = 3;
const COMPACT = new Intl.NumberFormat("en", { notation: "compact" });

interface Props {
  value: string;
  onChange: (modelId: string) => void;
}

const placeholder = (id: string): ModelOption => ({
  id, display_name: id, context_length: null, supports_tools: false, access: "", beta: false, reasoning: null,
  default_parameters: {}, prices: {}, price_known: false, warnings: [], stale: false,
});

/** Model picker. `value` is the saved model id and `onChange` receives the id the user selects. */
export function ModelPicker({ value, onChange }: Props) {
  const models = useListModelsQuery();
  const stats = useListLatencyQuery(PICKER_STATS);
  const [runProbe, probe] = useRunProbesMutation();
  const byModel = new Map<string, LatencyStats>((stats.data ?? []).map((s) => [s.model_id, s]));

  // A saved model stays selectable even when the catalog no longer lists it (or is down).
  const catalog = models.data ?? [];
  // A saved model that the catalog no longer lists (or cannot be loaded) stays selectable as a placeholder row.
  const rows = !value || models.isLoading || catalog.some((m) => m.id === value) ? catalog : [placeholder(value), ...catalog];

  const rowsOut = rows.filter((m) => m.price_known && m.prices.token_out != null);
  const cheapest = rowsOut.length ? rowsOut.reduce((a, b) => (b.prices.token_out! < a.prices.token_out! ? b : a)).id : null;
  const timed = rows.filter((m) => byModel.get(m.id)?.ttft_p50 != null);
  const fastest = timed.length ? timed.reduce((a, b) => (byModel.get(b.id)!.ttft_p50! < byModel.get(a.id)!.ttft_p50! ? b : a)).id : null;
  const price = (key: "token_in" | "token_cached" | "token_out") => (m: ModelOption) =>
    m.price_known ? perMillion(m.prices[key]) : <Tooltip title="Price unknown, set it under Prices"><span>{key === "token_in" ? "price unknown" : "-"}</span></Tooltip>;

  const columns: Column<ModelOption>[] = [
    { key: "select", header: "Select", width: 56, render: (m) => (
      <Radio checked={m.id === value} onChange={() => onChange(m.id)} slotProps={{ input: { "aria-label": `Select ${m.id}` } }} />
    ) },
    { key: "model", header: "Model", sortValue: (m) => (m.display_name || m.id).toLowerCase(), render: (m) => (
      <>
        <Typography variant="body1" component="span" sx={{ fontWeight: 550 }}>{m.display_name || m.id}</Typography>
        {m.display_name && m.display_name !== m.id && <Typography variant="caption" display="block" color="text.secondary" sx={{ fontFamily: MONO_FONT }}>{m.id}</Typography>}
      </>
    ) },
    { key: "context", header: "Context", numeric: true, sortValue: (m) => m.context_length ?? 0, render: (m) => (m.context_length ? COMPACT.format(m.context_length) : "-") },
    { key: "reasoning", header: "Reasoning", render: (m) => (m.reasoning ? (
      <>Yes{m.reasoning.default_on && <Box component="span" sx={{ ml: 1 }}><StatusChip tone="warning" label="on by default" /></Box>}</>
    ) : "No") },
    { key: "in", header: "Input", numeric: true, render: price("token_in") },
    { key: "cached", header: "Cached", numeric: true, render: price("token_cached") },
    { key: "out", header: "Output", numeric: true, sortValue: (m) => m.prices.token_out ?? Infinity, render: price("token_out") },
    { key: "ttft", header: "TTFT p50 / p95", numeric: true, sortValue: (m) => byModel.get(m.id)?.ttft_p50 ?? Infinity, render: (m) => {
      const s = byModel.get(m.id);
      if (s?.ttft_p50 == null) {
        return (
          <>
            <Typography component="span" variant="body2" color="text.secondary">not measured</Typography>{" "}
            <Button size="small" disabled={probe.isLoading} onClick={() => void runProbe({ model_ids: [m.id], runs: PICKER_PROBE_RUNS })} aria-label={`Run probe for ${m.id}`}>
              {probe.isLoading && probe.originalArgs?.model_ids[0] === m.id ? "Probing..." : "Run probe"}
            </Button>
          </>
        );
      }
      return <><LatencyPill ms={s.ttft_p50} budgetMs={s.budget_ms ?? undefined} />{s.ttft_p95 != null && <Typography variant="caption" color="text.secondary" display="block">{`p95 ${s.ttft_p95} ms`}</Typography>}</>;
    } },
    { key: "notes", header: "Notes", render: (m) => (
      <Box sx={{ display: "flex", gap: 1, flexWrap: "wrap" }}>
        {m.id === cheapest && <StatusChip tone="success" label="Cheapest" dot={false} />}
        {m.id === fastest && <StatusChip tone="info" label="Fastest" dot={false} />}
        {m.beta && <StatusChip tone="info" label="Beta" dot={false} />}
        {m.warnings.map((w) => <StatusChip key={w} tone="neutral" label={w} dot={false} />)}
        {m.stale && <StatusChip tone="warning" label="Stale" />}
      </Box>
    ) },
  ];

  return (
    <>
      {models.isError && <Alert severity="warning">Model list unavailable: {errorMessage(models.error)}. Showing the saved model only.</Alert>}
      {probe.isError && <Alert severity="error" sx={{ my: 1 }} onClose={() => probe.reset()}>{errorMessage(probe.error, "Probe failed")}</Alert>}
      <Typography variant="caption" color="text.secondary">Prices are INR per 1M tokens; latency is measured time to first token.</Typography>
      <DataTable label="Models" columns={columns} rows={rows} getRowId={(m) => m.id} selectedId={value} stickyHeader dense loading={models.isLoading} />
    </>
  );
}
