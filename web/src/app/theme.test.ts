import { describe, expect, it } from "vitest";
import type { Palette } from "@mui/material/styles";
import { theme } from "./theme";

const schemes = (theme as unknown as { colorSchemes: Record<"light" | "dark", { palette: Palette }> }).colorSchemes;

const lum = (hex: string) => {
  const [r, g, b] = [1, 3, 5].map((i) => {
    const c = parseInt(hex.slice(i, i + 2), 16) / 255;
    return c <= 0.03928 ? c / 12.92 : ((c + 0.055) / 1.055) ** 2.4;
  });
  return 0.2126 * r! + 0.7152 * g! + 0.0722 * b!;
};
const ratio = (a: string, b: string) => {
  const [hi, lo] = [lum(a), lum(b)].sort((x, y) => y - x);
  return (hi! + 0.05) / (lo! + 0.05);
};

describe("theme", () => {
  it("uses Inter and CSS variables", () => {
    expect(theme.typography.fontFamily).toContain("Inter Variable");
    expect(theme.vars).toBeTruthy();
  });

  it.each(["light", "dark"] as const)("%s palette meets WCAG contrast", (mode) => {
    const p = schemes[mode].palette;
    const bg = p.background.default;
    const paper = p.background.paper;
    expect(ratio(p.text.primary, bg)).toBeGreaterThanOrEqual(7);
    expect(ratio(p.text.secondary, paper)).toBeGreaterThanOrEqual(4.5);
    expect(ratio(p.primary.main, bg)).toBeGreaterThanOrEqual(4.5);
    expect(ratio(p.primary.contrastText, p.primary.main)).toBeGreaterThanOrEqual(4.5);
    for (const k of ["success", "warning", "error", "info", "primary"] as const) {
      expect(ratio(p[k].main, p[k].light), `${k} on subtle`).toBeGreaterThanOrEqual(4.5);
      expect(ratio(p[k].main, bg), `${k} on canvas`).toBeGreaterThanOrEqual(4.5);
    }
  });

  it("input border is a 3:1 non-text boundary", () => {
    expect(ratio("#8F8F89", "#FFFFFF")).toBeGreaterThanOrEqual(3);
    expect(ratio("#6F6F69", "#1A1A18")).toBeGreaterThanOrEqual(3);
  });
});
