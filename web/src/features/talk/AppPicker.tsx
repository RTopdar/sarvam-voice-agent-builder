import { Stack, TextField, Typography } from "@mui/material";
import type { Agent, App } from "../../types/api";

export function AppPicker({ apps, appId, disabled, agents, speakingId, onPick }: {
  apps: App[]; appId: string; disabled: boolean; agents: Agent[]; speakingId?: string; onPick: (id: string) => void;
}) {
  const shown = agents.find((a) => a.id === speakingId) ?? agents.find((a) => a.is_orchestrator);
  return (
    <Stack spacing={2}>
      <TextField select size="small" label="App" value={appId} disabled={disabled} onChange={(e) => onPick(e.target.value)}
        slotProps={{ select: { native: true }, inputLabel: { shrink: true } }} sx={{ maxWidth: 360 }}>
        <option value="" disabled>Choose an app…</option>
        {apps.map((a) => (
          <option key={a.id} value={a.id} disabled={!a.ready}>{a.ready ? a.name : `${a.name} (needs an orchestrator)`}</option>
        ))}
      </TextField>
      {shown && (
        <Typography variant="body2" color="text.secondary">
          {speakingId ? "Speaking now" : "Answers first"}: <strong>{shown.name}</strong> — voice {shown.voice.speaker}, {shown.languages.join(", ")}
        </Typography>
      )}
    </Stack>
  );
}
