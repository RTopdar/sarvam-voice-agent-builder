import { Alert, Box, Paper, Typography } from "@mui/material";
import { useEffect, useRef, useState } from "react";
import { useDebouncedValue } from "../../hooks/useDebouncedValue";
import { errorMessage } from "../../lib/apiError";
import type { PromptPreview } from "../../types/api";
import { usePreviewPromptMutation } from "./promptApi";

interface Props {
  appId: string;
  instructions: string;
  tone: string;
}

export function TokenMeter({ appId, instructions, tone }: Props) {
  const dInstructions = useDebouncedValue(instructions, 400);
  const dTone = useDebouncedValue(tone, 400);
  const [preview] = usePreviewPromptMutation();
  const [{ data, error }, setResult] = useState<{ data?: PromptPreview; error?: unknown }>({});
  const latest = useRef(0);

  // Request counter: only the newest request may write, and the last good count stays while a new one loads.
  useEffect(() => {
    const id = ++latest.current;
    preview({ app_id: appId, instructions: dInstructions, tone: dTone })
      .unwrap()
      .then((d) => { if (id === latest.current) setResult({ data: d }); })
      .catch((e: unknown) => { if (id === latest.current) setResult({ error: e }); });
  }, [preview, appId, dInstructions, dTone]);

  return (
    <Paper component="aside" aria-label="Token meter" variant="outlined" sx={{ p: 2, position: "sticky", top: 80 }}>
      <Typography variant="subtitle2" component="h2">Prompt tokens</Typography>
      {error ? (
        <Alert severity="error">{errorMessage(error, "Preview failed")}</Alert>
      ) : data ? (
        <>
          {data.layers.map((l) => (
            <Box key={l.name} sx={{ display: "flex", justifyContent: "space-between" }}>
              <Typography variant="body2">{l.name}</Typography>
              <Typography variant="body2">{l.tokens}</Typography>
            </Box>
          ))}
          <Box sx={{ display: "flex", justifyContent: "space-between", fontWeight: "bold", mt: 1 }}>
            <span>Total</span>
            <span>{data.total_tokens}</span>
          </Box>
          <Typography variant="caption" color="text.secondary">estimate (tiktoken {data.encoding})</Typography>
        </>
      ) : (
        <Typography variant="body2" color="text.secondary">Counting...</Typography>
      )}
    </Paper>
  );
}
