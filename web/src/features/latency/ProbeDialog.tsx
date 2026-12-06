import {
  Alert, Button, Checkbox, Dialog, DialogActions, DialogContent, DialogTitle, FormControlLabel, FormGroup, LinearProgress, Stack, TextField, Typography,
} from "@mui/material";
import { useState } from "react";
import { errorMessage } from "../../lib/apiError";
import { useListModelsQuery } from "../models/modelsApi";
import { useRunProbesMutation } from "./latencyApi";
import { LatencyTable } from "./LatencyTable";

export const MAX_PROBE_MODELS = 5;
const MAX_RUNS = 10;

export function ProbeDialog({ onClose }: { onClose: () => void }) {
  const models = useListModelsQuery();
  const [run, probe] = useRunProbesMutation();
  const [selected, setSelected] = useState<string[]>([]);
  const [runs, setRuns] = useState(3);
  const full = selected.length >= MAX_PROBE_MODELS;
  const runsValid = Number.isInteger(runs) && runs >= 1 && runs <= MAX_RUNS;
  const toggle = (id: string) => setSelected((s) => (s.includes(id) ? s.filter((x) => x !== id) : [...s, id]));

  return (
    <Dialog open onClose={probe.isLoading ? undefined : onClose} fullWidth maxWidth="lg" aria-labelledby="probe-title">
      <DialogTitle id="probe-title">Run latency probe</DialogTitle>
      <DialogContent>
        <Stack spacing={2} sx={{ pt: 1 }}>
          <Alert severity="info">Costs a few paise per run (200-token cap, 3 prompts). A probe can take up to 5 minutes; keep this window open.</Alert>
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
              <Typography variant="body2" sx={{ mt: 1 }}>Probing {selected.length} model(s), {runs} run(s) each. This can take several minutes; do not resubmit.</Typography>
            </div>
          )}
          {probe.isError && <Alert severity="error">{errorMessage(probe.error, "Probe failed")}</Alert>}
          {probe.data && (probe.data.length ? <LatencyTable rows={probe.data} label="Probe results" /> : <Alert severity="warning">The probe returned no samples.</Alert>)}
        </Stack>
      </DialogContent>
      <DialogActions>
        <Button onClick={onClose} disabled={probe.isLoading}>Close</Button>
        <Button variant="contained" disabled={probe.isLoading || selected.length === 0 || !runsValid} onClick={() => void run({ model_ids: selected, runs })}>
          {probe.isLoading ? "Probing..." : "Run probe"}
        </Button>
      </DialogActions>
    </Dialog>
  );
}
