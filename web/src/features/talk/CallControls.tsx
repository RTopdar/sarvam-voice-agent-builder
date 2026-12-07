import Mic from "@mui/icons-material/Mic";
import CallEnd from "@mui/icons-material/CallEnd";
import { Alert, Box, Button, LinearProgress, Stack, Typography } from "@mui/material";
import type { CallState } from "./callController";
import type { Phase } from "./useCall";

export const mmss = (s: number) => `${String(Math.floor(s / 60)).padStart(2, "0")}:${String(s % 60).padStart(2, "0")}`;

export function statusText(call: CallState, phase: Phase): string {
  if (call.status === "connecting") return "Connecting…";
  if (call.status === "ending") return "Ending the call…";
  if (call.status === "live") {
    return phase === "thinking" ? "Agent is thinking…" : phase === "speaking" ? "Agent is speaking — talk to interrupt" : "Listening — speak now";
  }
  return call.status === "idle" && call.endedReason ? "Call ended" : "Ready when you are";
}

export function CallControls({ call, phase, level, elapsed, maxCallS, canStart, onStart, onEnd }: {
  call: CallState; phase: Phase; level: number; elapsed: number; maxCallS: number;
  canStart: boolean; onStart: () => void; onEnd: () => void;
}) {
  const inCall = call.status === "connecting" || call.status === "live" || call.status === "ending";
  return (
    <Stack spacing={3} sx={{ alignItems: "center", py: 4 }}>
      {inCall ? (
        <Button size="large" variant="contained" color="error" startIcon={<CallEnd />} onClick={onEnd} disabled={call.status === "ending"}
          sx={{ minWidth: 200, height: 56, fontSize: 16 }}>End call</Button>
      ) : (
        <Button size="large" variant="contained" startIcon={<Mic />} onClick={onStart} disabled={!canStart}
          sx={{ minWidth: 200, height: 56, fontSize: 16 }}>Start call</Button>
      )}
      <Typography role="status" variant="h3" component="p">{statusText(call, phase)}</Typography>
      {call.status === "error" && <Alert severity="error" sx={{ maxWidth: 560 }}>{call.message}</Alert>}
      <Box sx={{ width: 240 }}>
        <LinearProgress variant="determinate" value={level * 100} aria-label="Microphone level" sx={{ height: 8, borderRadius: 4 }} />
        <Stack direction="row" sx={{ justifyContent: "space-between", mt: 1 }}>
          <Typography variant="caption" color="text.secondary">Mic level</Typography>
          <Typography variant="caption" color="text.secondary" className="num">{mmss(elapsed)} / {mmss(maxCallS)}</Typography>
        </Stack>
      </Box>
    </Stack>
  );
}
