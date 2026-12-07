import { Alert, Box, Stack, Typography } from "@mui/material";
import { memo, useEffect, useRef } from "react";
import type { Agent } from "../../types/api";
import { TurnChips } from "./TurnChips";
import type { TranscriptItem, TranscriptState } from "./transcriptReducer";

const bubble = { px: 3, py: 2, borderRadius: "8px", maxWidth: "min(560px, 90%)", whiteSpace: "pre-wrap", overflowWrap: "anywhere" } as const;

const NEAR_BOTTOM_PX = 80;
const HIDDEN = { position: "absolute", width: 1, height: 1, overflow: "hidden", clip: "rect(0 0 0 0)", whiteSpace: "nowrap" } as const;

function lastFinal(t: TranscriptState): string {
  for (let i = t.items.length - 1; i >= 0; i--) {
    const it = t.items[i];
    if (it?.kind === "caller") return `You said: ${it.text}`;
    if (it?.kind === "agent" && it.done && it.text) return `Agent said: ${it.text}`;
  }
  return "";
}

/** Memoised: the reducer keeps untouched items identical, so a streaming delta re-renders one bubble. */
const Bubble = memo(function Bubble({ item: it, name }: { item: TranscriptItem; name: string }) {
  if (it.kind === "caller") {
    return (
      <Box sx={{ alignSelf: "flex-end", ...bubble, bgcolor: "primary.light", color: "text.primary" }}>
        <Typography variant="caption" color="text.secondary" component="p">You</Typography>
        <Typography variant="body2" sx={{ whiteSpace: "pre-wrap" }}>{it.text}</Typography>
      </Box>
    );
  }
  if (it.kind === "handoff") {
    return (
      <Alert role="note" severity="info" icon={false}>
        <strong>{it.from} → {it.to}</strong>
        {it.announcement && <Typography variant="body2" component="span" sx={{ display: "block" }}>{it.announcement}</Typography>}
      </Alert>
    );
  }
  return (
    <Box sx={{ alignSelf: "flex-start", ...bubble, bgcolor: "action.hover", color: "text.primary" }}>
      <Typography variant="caption" color="text.secondary" component="p">
        {name}
        {it.interrupted && <Box component="span" sx={{ ml: 2, fontStyle: "italic", color: "warning.main" }}>interrupted</Box>}
      </Typography>
      <Typography variant="body2" sx={{ whiteSpace: "pre-wrap" }}>{it.text}</Typography>
      {it.done && <TurnChips done={it.done} />}
    </Box>
  );
});

export const TranscriptPane = memo(function TranscriptPane({ transcript, agents }: { transcript: TranscriptState; agents: Agent[] }) {
  const box = useRef<HTMLDivElement>(null);
  const pinned = useRef(true);
  const onScroll = () => {
    const el = box.current;
    if (el) pinned.current = el.scrollHeight - el.scrollTop - el.clientHeight < NEAR_BOTTOM_PX;
  };
  useEffect(() => {
    const el = box.current;
    if (el && pinned.current) el.scrollTop = el.scrollHeight;
  }, [transcript]);
  const name = (id: string) => agents.find((a) => a.id === id)?.name ?? "Agent";
  return (
    <>
    <Box data-testid="announcer" aria-live="polite" sx={HIDDEN}>{lastFinal(transcript)}</Box>
    <Stack ref={box} onScroll={onScroll} role="log" aria-label="Conversation transcript" aria-live="off" spacing={3}
      sx={{ minHeight: 240, maxHeight: 480, overflowY: "auto", p: 3, border: "1px solid var(--vap-border)", borderRadius: "8px" }}>
      {transcript.items.length === 0 && !transcript.partial && (
        <Typography color="text.secondary" variant="body2">Your conversation will appear here as you talk.</Typography>
      )}
      {transcript.items.map((it, i) => <Bubble key={i} item={it} name={it.kind === "agent" ? name(it.agentId) : ""} />)}
      {transcript.partial && (
        <Typography variant="body2" sx={{ alignSelf: "flex-end", fontStyle: "italic", color: "text.secondary" }}>{transcript.partial}</Typography>
      )}
    </Stack>
    </>
  );
});
