// Centred placeholder for an empty list or page: icon, title, optional text, and up to two actions.
import { Box, Stack, Typography } from "@mui/material";
import type { ReactNode } from "react";

/** Placeholder for an empty list. `compact` reduces the vertical padding for use inside cards and tables. */
export function EmptyState({ icon, title, body, action, secondary, compact }: {
  icon: ReactNode; title: string; body?: string; action?: ReactNode; secondary?: ReactNode; compact?: boolean;
}) {
  return (
    <Stack spacing={2} sx={{ alignItems: "center", textAlign: "center", mx: "auto", maxWidth: 360, py: compact ? 6 : 12 }}>
      <Box aria-hidden sx={{ width: 48, height: 48, borderRadius: 999, display: "grid", placeItems: "center", bgcolor: "primary.light", color: "primary.main", "& svg": { fontSize: 24 } }}>{icon}</Box>
      <Typography variant="h3" component="p">{title}</Typography>
      {body && <Typography variant="body2" color="text.secondary">{body}</Typography>}
      {(action || secondary) && <Stack direction="row" spacing={2}>{action}{secondary}</Stack>}
    </Stack>
  );
}
