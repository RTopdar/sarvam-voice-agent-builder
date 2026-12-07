// Chart colour palettes for the light and dark schemes, read through a hook so charts follow the active theme.
import { useColorScheme } from "@mui/material";

/** Categorical slots from docs/design/ui-design-system.md (validated for both schemes); fixed order, never cycled. */
export const CHART_COLORS = {
  light: ["#257de0", "#f47230", "#00b894", "#f2a600", "#ee7fac", "#008a17", "#6a4ce2", "#ec4647"],
  dark: ["#338ced", "#e76624", "#00a888", "#d28e05", "#e24d8b", "#0aac23", "#9887ef", "#eb6263"],
} as const;

/** The palette for the active colour scheme. Charts take colours by index in this fixed order. */
export function useChartColors(): readonly string[] {
  const { colorScheme } = useColorScheme();
  return CHART_COLORS[colorScheme === "dark" ? "dark" : "light"];
}
