// Status chip used across the admin UI. Its tone maps onto the theme palette.
import { Box, Chip } from "@mui/material";
import type { ReactNode } from "react";

/** Visual intent. Each tone maps to one MUI chip colour; `neutral` uses the default grey. */
export type Tone = "success" | "warning" | "error" | "info" | "neutral" | "accent";
const COLOR = { success: "success", warning: "warning", error: "error", info: "info", accent: "primary", neutral: "default" } as const;

/** Status is never colour-only: always a label plus a dot or icon. */
export function StatusChip({ tone, label, icon, dot = true }: { tone: Tone; label: string; icon?: ReactNode; dot?: boolean }) {
  const lead = icon ?? (dot ? <Box component="span" data-testid="status-dot" aria-hidden sx={{ width: 6, height: 6, borderRadius: 999, bgcolor: "currentColor", ml: "8px !important", mr: "-2px !important" }} /> : undefined);
  return <Chip size="small" color={COLOR[tone]} label={label} icon={lead as React.ReactElement | undefined}
    sx={tone === "neutral" ? { bgcolor: "action.selected", color: "text.secondary" } : undefined} />;
}
