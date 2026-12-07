// Titled group of fields used by the agent and app editors.
import { Box, Stack, Typography } from "@mui/material";
import type { ReactNode } from "react";

/** Plain heading plus description, no box: whitespace separates groups. */
export function FormSection({ title, description, children }: { title: string; description?: string; children: ReactNode }) {
  return (
    <Box component="section" aria-label={title}>
      <Typography variant="h2" component="h2">{title}</Typography>
      {description && <Typography variant="body2" color="text.secondary" sx={{ mb: 1 }}>{description}</Typography>}
      <Stack spacing={4} sx={{ mt: 3 }}>{children}</Stack>
    </Box>
  );
}
