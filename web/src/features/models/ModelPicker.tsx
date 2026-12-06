import { Alert, Button, Chip, Radio, Table, TableBody, TableCell, TableHead, TableRow, Typography } from "@mui/material";
import { errorMessage } from "../../lib/apiError";
import { perMillion } from "../../lib/format";
import type { LatencyStats, ModelOption } from "../../types/api";
import { useListLatencyQuery, useRunProbesMutation } from "../latency/latencyApi";
import { useListModelsQuery } from "./modelsApi";

const PICKER_STATS = { source: "probe", stage: "llm", days: 7 };
const PICKER_PROBE_RUNS = 3;

interface Props {
  value: string;
  onChange: (modelId: string) => void;
}

const placeholder = (id: string): ModelOption => ({
  id, display_name: id, context_length: null, supports_tools: false, access: "", beta: false, reasoning: null,
  default_parameters: {}, prices: {}, price_known: false, warnings: [], stale: false,
});

export function ModelPicker({ value, onChange }: Props) {
  const models = useListModelsQuery();
  const stats = useListLatencyQuery(PICKER_STATS);
  const [runProbe, probe] = useRunProbesMutation();
  const byModel = new Map<string, LatencyStats>((stats.data ?? []).map((s) => [s.model_id, s]));

  // A saved model stays selectable even when the catalog no longer lists it (or is down).
  const catalog = models.data ?? [];
  const rows = !value || models.isLoading || catalog.some((m) => m.id === value) ? catalog : [placeholder(value), ...catalog];

  return (
    <>
      {models.isError && <Alert severity="warning">Model list unavailable: {errorMessage(models.error)}. Showing the saved model only.</Alert>}
      {probe.isError && <Alert severity="error" sx={{ my: 1 }} onClose={() => probe.reset()}>{errorMessage(probe.error, "Probe failed")}</Alert>}
      <Table size="small" aria-label="Models">
        <caption style={{ captionSide: "top", textAlign: "left" }}>Prices are per 1M tokens; latency is measured time to first token.</caption>
        <TableHead>
          <TableRow>
            <TableCell padding="checkbox"><span hidden>Select</span></TableCell>
            <TableCell>Model</TableCell><TableCell>Context</TableCell><TableCell>Reasoning</TableCell>
            <TableCell>In</TableCell><TableCell>Cached</TableCell><TableCell>Out</TableCell>
            <TableCell>TTFT p50 / p95</TableCell><TableCell>Notes</TableCell>
          </TableRow>
        </TableHead>
        <TableBody>
          {rows.map((m) => {
            const s = byModel.get(m.id);
            return (
              <TableRow key={m.id} selected={m.id === value} hover>
                <TableCell padding="checkbox">
                  <Radio checked={m.id === value} onChange={() => onChange(m.id)} slotProps={{ input: { "aria-label": `Select ${m.id}` } }} />
                </TableCell>
                <TableCell>{m.display_name || m.id}{m.display_name && m.display_name !== m.id && <Typography variant="caption" display="block">{m.id}</Typography>}</TableCell>
                <TableCell>{m.context_length?.toLocaleString() ?? "-"}</TableCell>
                <TableCell>
                  {m.reasoning ? "Yes" : "No"}
                  {m.reasoning?.default_on && <Chip size="small" color="warning" label="on by default" sx={{ ml: 1 }} />}
                </TableCell>
                {m.price_known ? (
                  <>
                    <TableCell>{perMillion(m.prices.token_in)}</TableCell>
                    <TableCell>{perMillion(m.prices.token_cached)}</TableCell>
                    <TableCell>{perMillion(m.prices.token_out)}</TableCell>
                  </>
                ) : (
                  <TableCell colSpan={3}>price unknown</TableCell>
                )}
                <TableCell>
                  {s?.ttft_p50 != null ? (
                    `${s.ttft_p50} ms${s.ttft_p95 != null ? ` / ${s.ttft_p95} ms` : ""}`
                  ) : (
                    <>
                      <Typography component="span" variant="body2" color="text.secondary">not measured</Typography>{" "}
                      <Button size="small" disabled={probe.isLoading} onClick={() => void runProbe({ model_ids: [m.id], runs: PICKER_PROBE_RUNS })} aria-label={`Run probe for ${m.id}`}>
                        {probe.isLoading && probe.originalArgs?.model_ids[0] === m.id ? "Probing..." : "Run probe"}
                      </Button>
                    </>
                  )}
                </TableCell>
                <TableCell>
                  {m.warnings.map((w) => <Chip key={w} size="small" label={w} sx={{ mr: 0.5 }} />)}
                  {m.stale && <Typography variant="caption" display="block">price may be stale</Typography>}
                </TableCell>
              </TableRow>
            );
          })}
        </TableBody>
      </Table>
    </>
  );
}
