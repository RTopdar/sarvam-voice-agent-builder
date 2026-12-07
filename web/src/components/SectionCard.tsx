// Outlined card that groups one block of a page, with optional actions and a red-edged "danger" variant.
import { Box, Paper, Stack, Typography } from "@mui/material";
import type { ReactNode } from "react";

/** Titled section card. `tone="danger"` adds a red left edge for destructive actions. */
export function SectionCard({ title, description, actions, tone = "default", children }: {
  title: string; description?: string; actions?: ReactNode; tone?: "default" | "danger"; children?: ReactNode;
}) {
  return (
    <Paper variant="outlined" component="section" aria-label={title} sx={{ p: 5, ...(tone === "danger" && { borderLeft: "2px solid var(--mui-palette-error-main)" }) }}>
      <Stack direction="row" sx={{ alignItems: "flex-start", mb: children ? 4 : 0 }}>
        <Box sx={{ flexGrow: 1 }}>
          <Typography variant="h3" component="h2">{title}</Typography>
          {description && <Typography variant="body2" color="text.secondary">{description}</Typography>}
        </Box>
        {actions}
      </Stack>
      {children}
    </Paper>
  );
}
