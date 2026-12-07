// Page title row: title, optional status badge, description, and action buttons on the right.
import { Box, Stack, Typography } from "@mui/material";
import type { ReactNode } from "react";

/** Header block for a page. `status` sits beside the title, and `actions` are grouped on the right. */
export function PageHeader({ title, description, actions, status }: {
  title: string; description?: ReactNode; actions?: ReactNode; status?: ReactNode;
}) {
  return (
    <Stack direction="row" spacing={4} sx={{ alignItems: "flex-start", flexWrap: "wrap", rowGap: 3, mb: 6 }}>
      <Box sx={{ flex: "1 1 240px", minWidth: 0 }}>
        <Stack direction="row" spacing={3} sx={{ alignItems: "center" }}>
          <Typography variant="h1" sx={{ overflowWrap: "anywhere" }}>{title}</Typography>
          {status}
        </Stack>
        {description && <Typography variant="body2" color="text.secondary" component="div" sx={{ mt: 1, maxWidth: "72ch" }}>{description}</Typography>}
      </Box>
      {actions && <Stack direction="row" spacing={2} sx={{ alignItems: "center", flexWrap: "wrap" }}>{actions}</Stack>}
    </Stack>
  );
}
