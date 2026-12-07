// Small keyboard-key badge, used for shortcut hints.
import { Box } from "@mui/material";

/** Renders a key label such as "Ctrl K". `children` is text only. */
export function Kbd({ children }: { children: string }) {
  return (
    <Box component="kbd" sx={{ display: "inline-flex", alignItems: "center", minHeight: 20, px: 1.5, borderRadius: "4px", border: "1px solid var(--vap-border)", bgcolor: "var(--vap-subtle)", color: "text.secondary", fontFamily: "inherit", fontSize: 11, lineHeight: 1 }}>
      {children}
    </Box>
  );
}
