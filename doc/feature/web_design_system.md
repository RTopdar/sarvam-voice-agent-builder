---
type: Module
title: Web design system (theme, tokens, shared components)
description: MUI v7 theme with CSS variables and light/dark schemes, CSS tokens, chart palette, and the shared presentational components.
resource: web/src/app/theme.ts, web/src/styles/tokens.css, web/src/components, web/src/lib/chartColors.ts
tags: [web, design, theme, components]
status: stable
---

# Web design system

Source of truth: `docs/design/ui-design-system.md` (exact hex values, type scale, radii, motion).

## Parts

- `app/theme.ts`: `createTheme` with `cssVariables` and `colorSchemeSelector: '[data-mui-color-scheme="%s"]'`, light and dark palettes, Inter Variable typography, component overrides (36px controls, bordered tables, no ripple, no all-caps). `theme.test.ts` asserts WCAG contrast over both palettes.
- `styles/tokens.css`: non-MUI variables (`--vap-focus`, `--vap-sidebar`, `--vap-border`, `--vap-input-border`), the `.num` tabular class and the global `:focus-visible` ring.
- `index.html` inline script sets `data-mui-color-scheme` from `localStorage["mui-mode"]` before first paint (no flash).
- `lib/chartColors.ts`: validated categorical palette per scheme; `useChartColors()` picks by scheme. Latency p50 = slot 1, p95 = slot 2.
- `components/`: `PageHeader`, `StatusChip` (text plus dot or icon, never colour only), `LatencyPill`, `StatCard`, `EmptyState`, `DataTable` (sortable with `aria-sort`, skeleton rows, empty slot), `Skeletons`, `SectionCard`, `FormSection`, `SaveBar`, `Kbd`.

Deviations from the spec are listed in `.superpowers/sdd/2026-12-06-admin-foundation/ui-redesign-report.md`.
