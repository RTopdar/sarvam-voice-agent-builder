// Start and end button, status line, notices and mic meter for the talk page. It only renders the state it is given.
import Mic from "@mui/icons-material/Mic";
import CallEnd from "@mui/icons-material/CallEnd";
import { Alert, Box, Button, Stack, Typography } from "@mui/material";
import { CALL_ENDED_TEXT, type CallState } from "./callController";
import { MicMeter, type LevelStore } from "./MicMeter";
import type { Phase } from "./useCall";

/** Formats seconds as mm:ss for the call timer. */
export const mmss = (s: number) => `${String(Math.floor(s / 60)).padStart(2, "0")}:${String(s % 60).padStart(2, "0")}`;

/** The one-line status under the call button, derived from the call state and, while live, the conversation phase. */
export function statusText(call: CallState, phase: Phase): string {
  if (call.status === "connecting") return "Connecting…";
  if (call.status === "ending") return "Ending the call…";
  if (call.status === "live") {
    return phase === "thinking" ? "Agent is thinking…" : phase === "speaking" ? "Agent is speaking — talk to interrupt" : "Listening — speak now";
  }
  return call.status === "idle" && call.endedReason ? "Call ended" : "Ready when you are";
}

/** Call button, status line, notices and mic meter. Start stays disabled until `canStart` is true. */
export function CallControls({ call, phase, level, elapsed, maxCallS, canStart, startHint, notice, onStart, onEnd }: {
  call: CallState; phase: Phase; level: LevelStore; elapsed: number; maxCallS: number;
  canStart: boolean; startHint?: string; notice?: string | null; onStart: () => void; onEnd: () => void;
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
      {!inCall && !canStart && startHint && <Typography variant="body2" color="text.secondary">{startHint}</Typography>}
      <Typography role="status" variant="h3" component="p">{statusText(call, phase)}</Typography>
      {call.status === "idle" && call.endedReason && call.endedReason !== CALL_ENDED_TEXT && (
        <Typography variant="body2" color="text.secondary">{call.endedReason}</Typography>
      )}
      {notice && <Alert severity="warning" sx={{ maxWidth: 560 }}>{notice}</Alert>}
      {call.status === "error" && <Alert severity="error" sx={{ maxWidth: 560 }}>{call.message}</Alert>}
      <Box sx={{ width: 240 }}>
        <MicMeter store={level} active={call.status === "live"} />
        <Stack direction="row" sx={{ justifyContent: "space-between", mt: 1 }}>
          <Typography variant="caption" color="text.secondary">Mic level</Typography>
          <Typography variant="caption" color="text.secondary" className="num">{mmss(elapsed)} / {mmss(maxCallS)}</Typography>
        </Stack>
      </Box>
    </Stack>
  );
}
