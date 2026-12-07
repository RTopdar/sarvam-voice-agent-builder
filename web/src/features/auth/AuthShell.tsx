// Two-column layout shared by the sign-in and sign-up pages. The right-hand brand panel is decorative and hidden on small screens.
import GraphicEq from "@mui/icons-material/GraphicEq";
import { Box, Stack, Typography } from "@mui/material";
import type { ReactNode } from "react";

const HEIGHTS = [10, 18, 28, 14, 36, 22, 44, 30, 52, 26, 60, 38, 48, 20, 56, 34, 64, 42, 50, 24, 58, 32, 46, 16, 54, 28, 40, 12, 36, 22, 30, 14, 26, 18, 22, 10, 16, 12, 14, 8];
const FACTS = ["Response gap p90 tracked per call", "Per-agent cost in INR", "Indic languages from day one"];

/** Static decorative waveform: no animation, hidden from assistive tech. */
function Waveform() {
  return (
    <svg viewBox="0 0 400 80" width="100%" height={80} role="presentation" focusable="false">
      {HEIGHTS.map((h, i) => (
        <rect key={i} x={i * 10 + 2} y={40 - h / 2} width={5} height={h} rx={2.5} fill="#3CC4BE" opacity={0.85 - (0.6 * i) / (HEIGHTS.length - 1)} />
      ))}
    </svg>
  );
}

/** Layout for the sign-in and sign-up pages: a form column with the title, plus a decorative brand panel on wide screens. */
export function AuthShell({ title, children }: { title: string; children: ReactNode }) {
  return (
    <Box sx={{ display: "flex", minHeight: "100vh" }}>
      <Box sx={{ width: { xs: "100%", md: 480 }, flexShrink: 0, display: "grid", placeItems: "center", p: 6, bgcolor: "background.default" }}>
        <Stack spacing={5} sx={{ width: "100%", maxWidth: 360 }}>
          <Box aria-hidden sx={{ width: 24, height: 24, borderRadius: "4px", display: "grid", placeItems: "center", bgcolor: "primary.main", color: "primary.contrastText" }}>
            <GraphicEq sx={{ fontSize: 16 }} />
          </Box>
          <Typography variant="h1">{title}</Typography>
          {children}
        </Stack>
      </Box>
      <Box aria-hidden="true" data-testid="brand-panel" sx={{ display: { xs: "none", md: "flex" }, flex: 1, flexDirection: "column", justifyContent: "center", gap: 8, p: 12, bgcolor: "var(--vap-brand-ground)", color: "#ECECEA" }}>
        <Typography component="p" sx={{ fontSize: 28, lineHeight: "36px", fontWeight: 650, letterSpacing: "-0.02em", maxWidth: 480 }}>
          Voice agents your team can ship and measure.
        </Typography>
        <Box sx={{ maxWidth: 480 }}><Waveform /></Box>
        <Stack component="ul" spacing={2} sx={{ m: 0, p: 0, listStyle: "none", color: "#A3A39E", fontSize: 14 }}>
          {FACTS.map((f) => <li key={f}>{f}</li>)}
        </Stack>
      </Box>
    </Box>
  );
}
