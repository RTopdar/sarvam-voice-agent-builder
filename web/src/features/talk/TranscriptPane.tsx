import { Alert, Box, Stack, Typography } from "@mui/material";
import { useEffect, useRef } from "react";
import type { Agent } from "../../types/api";
import { TurnChips } from "./TurnChips";
import type { TranscriptState } from "./transcriptReducer";

const bubble = { px: 3, py: 2, borderRadius: "8px", maxWidth: "min(560px, 90%)", whiteSpace: "pre-wrap", overflowWrap: "anywhere" } as const;

export function TranscriptPane({ transcript, agents }: { transcript: TranscriptState; agents: Agent[] }) {
  const end = useRef<HTMLDivElement>(null);
  useEffect(() => { end.current?.scrollIntoView?.({ block: "end" }); }, [transcript]);
  const name = (id: string) => agents.find((a) => a.id === id)?.name ?? "Agent";
  return (
    <Stack role="log" aria-label="Conversation transcript" aria-live="polite" spacing={3}
      sx={{ minHeight: 240, maxHeight: 480, overflowY: "auto", p: 3, border: "1px solid var(--vap-border)", borderRadius: "8px" }}>
      {transcript.items.length === 0 && !transcript.partial && (
        <Typography color="text.secondary" variant="body2">Your conversation will appear here as you talk.</Typography>
      )}
      {transcript.items.map((it, i) => {
        if (it.kind === "caller") {
          return (
            <Box key={i} sx={{ alignSelf: "flex-end", ...bubble, bgcolor: "primary.light", color: "text.primary" }}>
              <Typography variant="caption" color="text.secondary" component="p">You</Typography>
              <Typography variant="body2" sx={{ whiteSpace: "pre-wrap" }}>{it.text}</Typography>
            </Box>
          );
        }
        if (it.kind === "handoff") {
          return (
            <Alert key={i} role="note" severity="info" icon={false}>
              <strong>{it.from} → {it.to}</strong>
              {it.announcement && <Typography variant="body2" component="span" sx={{ display: "block" }}>{it.announcement}</Typography>}
            </Alert>
          );
        }
        return (
          <Box key={i} sx={{ alignSelf: "flex-start", ...bubble, bgcolor: "action.hover", color: "text.primary" }}>
            <Typography variant="caption" color="text.secondary" component="p">
              {name(it.agentId)}
              {it.interrupted && <Box component="span" sx={{ ml: 2, fontStyle: "italic", color: "warning.main" }}>interrupted</Box>}
            </Typography>
            <Typography variant="body2" sx={{ whiteSpace: "pre-wrap" }}>{it.text}</Typography>
            {it.done && <TurnChips done={it.done} />}
          </Box>
        );
      })}
      {transcript.partial && (
        <Typography variant="body2" sx={{ alignSelf: "flex-end", fontStyle: "italic", color: "text.secondary" }}>{transcript.partial}</Typography>
      )}
      <div ref={end} />
    </Stack>
  );
}
