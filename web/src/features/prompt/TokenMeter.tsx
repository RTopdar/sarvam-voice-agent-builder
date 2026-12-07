// Live prompt-size panel: total tokens and a per-layer breakdown, refreshed as the instructions and tone change.
import { Alert, Box, Paper, Typography } from "@mui/material";
import { useEffect, useRef, useState } from "react";
import { useDebouncedValue } from "../../hooks/useDebouncedValue";
import { errorMessage } from "../../lib/apiError";
import type { PromptPreview } from "../../types/api";
import { useChartColors } from "../../lib/chartColors";
import { usePreviewPromptMutation } from "./promptApi";

interface Props {
  appId: string;
  instructions: string;
  tone: string;
}

/** Prompt-size panel. Input is debounced by 400 ms, and only the newest preview is shown. */
export function TokenMeter({ appId, instructions, tone }: Props) {
  const dInstructions = useDebouncedValue(instructions, 400);
  const dTone = useDebouncedValue(tone, 400);
  const [preview] = usePreviewPromptMutation();
  const [{ data, error }, setResult] = useState<{ data?: PromptPreview; error?: unknown }>({});
  const latest = useRef(0);
  const colors = useChartColors();

  // Request counter: only the newest request may write, and the last good count stays while a new one loads.
  useEffect(() => {
    const id = ++latest.current;
    preview({ app_id: appId, instructions: dInstructions, tone: dTone })
      .unwrap()
      .then((d) => { if (id === latest.current) setResult({ data: d }); })
      .catch((e: unknown) => { if (id === latest.current) setResult({ error: e }); });
  }, [preview, appId, dInstructions, dTone]);

  const total = data?.total_tokens ?? 0;
  return (
    <Paper component="aside" aria-label="Token meter" variant="outlined" sx={{ p: 4, position: "sticky", top: 72, minWidth: 0 }}>
      <Typography variant="h3" component="h2">Prompt size</Typography>
      {error ? (
        <Alert severity="error">{errorMessage(error, "Preview failed")}</Alert>
      ) : data ? (
        <>
          <Typography component="p" className="num" aria-live="polite" sx={{ fontSize: 28, lineHeight: "32px", fontWeight: 600, letterSpacing: "-0.02em", my: 2 }}>
            {data.total_tokens}<Box component="span" sx={{ fontSize: 14, color: "text.secondary", ml: 1, fontWeight: 400 }}>tokens</Box>
          </Typography>
          <Box aria-hidden sx={{ display: "flex", gap: "2px", height: 4, mb: 3 }}>
            {data.layers.map((l, i) => l.tokens > 0 && <Box key={l.name} sx={{ flex: l.tokens / Math.max(total, 1), bgcolor: colors[i % 4], borderRadius: 1 }} />)}
          </Box>
          {data.layers.map((l, i) => (
            <Box key={l.name} sx={{ display: "flex", alignItems: "center", gap: 2, py: "2px" }}>
              <Box aria-hidden sx={{ width: 8, height: 8, borderRadius: "2px", bgcolor: colors[i % 4] }} />
              <Typography variant="body2" sx={{ flexGrow: 1 }}>{l.name}</Typography>
              <Typography variant="body2" className="num">{l.tokens}</Typography>
            </Box>
          ))}
          <Typography variant="caption" color="text.secondary" component="p" sx={{ mt: 2 }}>estimate (tiktoken {data.encoding})</Typography>
        </>
      ) : (
        <Typography variant="body2" color="text.secondary" sx={{ mt: 2 }}>Counting...</Typography>
      )}
    </Paper>
  );
}
