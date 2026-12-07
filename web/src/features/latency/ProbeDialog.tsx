// Dialog that runs latency probes against up to five chosen models and shows the measured results.
import {
  Alert, Button, Checkbox, Dialog, DialogActions, DialogContent, DialogTitle, FormControlLabel, FormGroup, LinearProgress, Stack, TextField, Typography,
} from "@mui/material";
import { useState } from "react";
import { errorMessage } from "../../lib/apiError";
import { useListModelsQuery } from "../models/modelsApi";
import { useRunProbesMutation } from "./latencyApi";
import { LatencyTable } from "./LatencyTable";

/** Most models one probe run can measure, matching the selection limit in the dialog. */
export const MAX_PROBE_MODELS = 5;
const MAX_RUNS = 10;

/** Dialog that runs probes on chosen models and shows the results. A probe keeps running if the dialog is closed. */
export function ProbeDialog({ onClose }: { onClose: () => void }) {
  const models = useListModelsQuery();
  // Fixed cache key: the pending/result state survives closing and reopening the dialog.
  const [run, probe] = useRunProbesMutation({ fixedCacheKey: "latency-probe" });
  const [selected, setSelected] = useState<string[]>([]);
  const [runs, setRuns] = useState(3);
  const full = selected.length >= MAX_PROBE_MODELS;
  const runsValid = Number.isInteger(runs) && runs >= 1 && runs <= MAX_RUNS;
  const toggle = (id: string) => setSelected((s) => (s.includes(id) ? s.filter((x) => x !== id) : [...s, id]));

  return (
    <Dialog open onClose={onClose} fullWidth maxWidth="lg" aria-labelledby="probe-title">
      <DialogTitle id="probe-title">Run latency probe</DialogTitle>
      <DialogContent>
        <Stack spacing={2} sx={{ pt: 1 }}>
          <Alert severity="info">Costs a few paise per run: up to 1,024 output tokens per call, 3 prompts per run. A probe can take up to 5 minutes; you can close this window and it keeps running. Reasoning models may take longer; a call that hits the token cap is recorded as a failure.</Alert>
          {models.isError && <Alert severity="warning">Model list unavailable: {errorMessage(models.error)}</Alert>}
          <Typography variant="subtitle2">Models (up to {MAX_PROBE_MODELS})</Typography>
          <FormGroup>
            {(models.data ?? []).map((m) => (
              <FormControlLabel
                key={m.id}
                label={m.id}
                control={<Checkbox checked={selected.includes(m.id)} disabled={probe.isLoading || (full && !selected.includes(m.id))} onChange={() => toggle(m.id)} />}
              />
            ))}
          </FormGroup>
          <TextField
            type="number" label="Runs per model" size="small" value={runs} disabled={probe.isLoading} sx={{ maxWidth: 200 }}
            onChange={(e) => setRuns(Number(e.target.value))} error={!runsValid} helperText={runsValid ? "1 - 10" : "Enter a whole number from 1 to 10"}
            slotProps={{ htmlInput: { min: 1, max: MAX_RUNS } }}
          />
          {probe.isLoading && (
            <div role="status">
              <LinearProgress />
              <Typography variant="body2" sx={{ mt: 1 }}>Probing {selected.length} model(s), {runs} run(s) each x 3 prompts per model. This can take several minutes and keeps running if you close this window.</Typography>
            </div>
          )}
          {probe.isError && <Alert severity="error">{errorMessage(probe.error, "Probe failed")}</Alert>}
          {probe.data && (probe.data.length ? <LatencyTable rows={probe.data} label="Probe results" /> : <Alert severity="warning">The probe returned no samples.</Alert>)}
        </Stack>
      </DialogContent>
      <DialogActions>
        <Button onClick={onClose}>{probe.isLoading ? "Run in background / Close" : "Close"}</Button>
        <Button variant="contained" disabled={probe.isLoading || selected.length === 0 || !runsValid} onClick={() => void run({ model_ids: selected, runs })}>
          {probe.isLoading ? "Probing..." : "Run probe"}
        </Button>
      </DialogActions>
    </Dialog>
  );
}
