// Metric tile: label, large value with optional unit, an "Over budget" marker for the error tone, and a footnote.
import { Box, Paper, Skeleton, Typography } from "@mui/material";
import ErrorOutline from "@mui/icons-material/ErrorOutline";
import { StatusChip } from "./StatusChip";

/** Metric tile. `data-*` props are forwarded to the root element (LatencyPage uses `data-over-budget`). */
export function StatCard({ label, value, unit, footnote, tone = "default", loading, ...rest }: {
  label: string; value: string; unit?: string; footnote?: string; tone?: "default" | "error" | "warning"; loading?: boolean;
} & Record<`data-${string}`, string | undefined>) {
  return (
    <Paper variant="outlined" {...rest} sx={{ p: 4, borderColor: tone === "error" ? "color-mix(in srgb, var(--mui-palette-error-main) 40%, transparent)" : undefined }}>
      <Typography variant="body2" color="text.secondary">{label}</Typography>
      {loading ? <Skeleton variant="rounded" height={32} width={96} sx={{ my: 1 }} /> : (
        <Typography component="p" className="num" sx={{ fontSize: 28, lineHeight: "32px", fontWeight: 600, letterSpacing: "-0.02em", mt: 1 }}>
          {value}{unit && <Box component="span" sx={{ fontSize: 14, color: "text.secondary", ml: 1, fontWeight: 400, letterSpacing: 0 }}>{unit}</Box>}
        </Typography>
      )}
      {tone === "error" && <Box sx={{ mt: 1 }}><StatusChip tone="error" label="Over budget" icon={<ErrorOutline />} /></Box>}
      {footnote && <Typography variant="caption" color="text.secondary" component="p" sx={{ mt: 1 }}>{footnote}</Typography>}
    </Paper>
  );
}
