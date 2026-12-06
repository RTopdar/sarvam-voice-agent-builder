# Admin UI design system (React 19 + MUI v7 + @mui/x-charts)

Status: spec. Target: calm, Notion/Linear-grade admin. No new heavy deps; MUI theme overrides + CSS variables. Only optional new package: `@fontsource-variable/inter`.

## 0. Sources (verified fetched unless marked)

1. MUI CSS theme variables: https://mui.com/material-ui/customization/css-theme-variables/overview/ - `cssVariables` + `colorSchemes` avoid dark-mode flicker, sync across tabs, no nested themes; cost is both schemes' vars in the HTML.
2. Radix Colors, understanding the scale: https://www.radix-ui.com/colors/docs/palette-composition/understanding-the-scale - 12 steps by job: 1-2 backgrounds, 3-5 component bg (normal/hover/pressed), 6-8 borders, 9-10 solid, 11-12 text. Our neutral and accent ramps follow these roles.
3. Linear, how we redesigned the UI: https://linear.app/now/how-we-redesigned-the-linear-ui - perceptual (LCH) colour from few variables, less coloured chrome, Inter for text, higher-density quieter navigation.
4. Vercel Geist: https://vercel.com/geist/introduction - one system of radii, fills, strokes, shadows as presets; Geist Sans/Mono pairing; grid as identity.
5. shadcn/ui theming: https://ui.shadcn.com/docs/theming - token pairs (`x` + `x-foreground`), `--radius` base 0.625rem with derived scale, border = 10% white in dark, dedicated `sidebar-*` and `chart-*` tokens.
6. Material 3 Expressive: https://m3.material.io/blog/building-with-m3-expressive - expressive layer = motion, shape, type, colour; we take only spring-free, restrained motion and shape-by-role.
7. WCAG 2.2 Focus Appearance / non-text contrast: https://www.w3.org/WAI/WCAG22/Understanding/focus-appearance.html - visible focus always; indicator >= 2px perimeter and 3:1 change; non-text UI 3:1 (1.4.11).
8. MDN prefers-reduced-motion: https://developer.mozilla.org/en-US/docs/Web/CSS/@media/prefers-reduced-motion - replace scale/pan with opacity fades, keep UI usable.
9. Stripe empty-state pattern: https://docs.stripe.com/stripe-apps/patterns/empty-state - explain why empty + give next step; first-use gets a CTA, zero filter results gets plain text; specific titles ("No transactions yet").
10. Notion help, sidebar: https://www.notion.com/help/sidebar - sidebar built for focus, collapsible; content is the design (third-party "Notion style" kits use warm off-white sidebar, hover-revealed actions - unofficial, treated as hints only).
11. dataviz skill (local, `validate_palette.js`): categorical hues fixed order, never cycled, no dual axes, status colours reserved and paired with icon + label, thin marks. Palette below validated with it.
12. frontend-design skill (local): avoid templated tells (cream+terracotta, all-caps eyebrows, identical rounded cards, gradient washes, middle-dot meta strings, "->" on buttons); spend boldness in one place.
13. Not re-fetched (fetch failed in this session; from standard knowledge, verify before citing): WCAG 2.5.8 target size min 24x24 CSS px; WAI-ARIA APG modal dialog (focus trap, Esc closes, focus returns to trigger) - governs the Cmd+K palette; Inter (rsms.me/inter) `font-feature-settings: "tnum"` for tabular figures.

## 1. Principles

1. Calm: neutral canvas, ONE accent (deep teal "Signal"). Colour means something (state, selection, primary action), never decoration.
2. Content-first: chrome recedes (borders over shadows, 13-14px UI text, no coloured app bar). Page title and data are the highest contrast things on screen.
3. Dense but airy: 36px controls, 40px table rows, 24px between sections; whitespace separates groups instead of boxes. No card-in-card.
4. Numbers are first-class: every numeric column and stat is tabular, right-aligned, with human units (INR per 1M tokens, ms, %).
5. One bold moment: the voice console (live level meter + transcript) and Latency stat row are the only places with scale/colour energy. Everything else is quiet.
6. State is never colour-only: status chips carry dot/icon + text; over-budget carries icon + "over budget" text.
7. Every empty/loading/error state is designed: skeletons shaped like content, empty states with a next action, errors say what to do.
8. Keyboard-first: visible focus ring everywhere, Cmd/Ctrl+K palette, `?`-free shortcuts shown as hints.

## 2. Tokens

### 2.1 Colour (hex; WCAG ratios in section 7)

Neutral ramp (stone-ish, slightly warm so it does not read as default MUI grey):

| step | hex | use |
|---|---|---|
| n0 | `#FFFFFF` | light canvas, raised surfaces |
| n25 | `#FAFAF9` | light page-subtle |
| n50 | `#F5F5F4` | light sidebar, table header, hover |
| n100 | `#EDEDEB` | light pressed / selected neutral |
| n200 | `#E2E2DF` | light border |
| n300 | `#D4D4D0` | light divider-strong, input border at rest (decor only) |
| n400 | `#8F8F89` | light border-strong (3.25:1, non-text) |
| n500 | `#6B6B66` | light text-tertiary |
| n600 | `#5A5A55` | light text-secondary |
| n900 | `#191917` | light text-primary |
| d-bg | `#121211` | dark canvas |
| d-side | `#0E0E0D` | dark sidebar |
| d-surface | `#1A1A18` | dark card/paper |
| d-raised | `#222220` | dark menus, dialogs, hover rows |
| d-hover | `#2A2A27` | dark hover/selected |
| d-border | `#2E2E2B` | dark border |
| d-border-strong | `#6F6F69` | dark input border / non-text (3.71:1) |
| d-text | `#ECECEA` | dark text-primary |
| d-text-2 | `#A3A39E` | dark text-secondary |
| d-text-3 | `#8A8A84` | dark text-tertiary |

Semantic roles:

| role | light | dark |
|---|---|---|
| accent (solid/main) | `#0B6B69` | `#3CC4BE` |
| accent hover | `#095856` | `#63D5CF` |
| on-accent text | `#FFFFFF` | `#0E1413` |
| accent-subtle bg | `#E6F4F3` | `#12302F` |
| success text / main | `#1A7F37` | `#4CC26B` |
| success-subtle | `#E8F5EC` | `#1F2A22` |
| warning text / main | `#8A5A00` | `#E3B341` |
| warning-subtle | `#FFF4D6` | `#2B2412` |
| error main (text on subtle) | `#C62828` | `#FF6B6B` |
| error solid button | `#B42318` | `#E5484D` (text `#0E1413`; contrast not computed) |
| error-subtle | `#FDECEC` | `#2E1A1A` |
| info text / main | `#0B5CAD` | `#5AA9F0` |
| info-subtle | `#E7F0FA` | `#16263A` |
| focus ring | `#0B6B69` | `#3CC4BE` |
| scrim | `rgba(15,15,14,.40)` | `rgba(0,0,0,.60)` |

Surfaces/borders: light canvas `#FFFFFF`, sidebar `#F5F5F4`, paper `#FFFFFF` with 1px `#E2E2DF`; dark canvas `#121211`, sidebar `#0E0E0D`, paper `#1A1A18` with 1px `#2E2E2B`.

Chart categorical (validated with dataviz `validate_palette.js`, all checks PASS in both modes; adjacent CVD dE 11.8 light / 10.1 dark; use in this fixed order, 9th+ folds to "Other"):

| slot | hue | light | dark |
|---|---|---|---|
| 1 | blue | `#257de0` | `#338ced` |
| 2 | orange | `#f47230` | `#e76624` |
| 3 | aqua | `#00b894` | `#00a888` |
| 4 | yellow | `#f2a600` | `#d28e05` |
| 5 | magenta | `#ee7fac` | `#e24d8b` |
| 6 | green | `#008a17` | `#0aac23` |
| 7 | violet | `#6a4ce2` | `#9887ef` |
| 8 | red | `#ec4647` | `#eb6263` |

Rules: light slots 2,3,4,5 are under 3:1 on white, so every chart with them ships a legend + direct end-labels or a table view (relief rule). Scatter/small-multiples cap at 3 series (first three pass all-pairs). The UI accent teal is NOT a chart series colour (charts use slots above) so accent never reads as data. Latency: p50 = slot 1, p95 = slot 2. Budget line = error colour dashed, with text label. Grid lines: border colour at 60% opacity, axis text text-secondary 12px tabular.

### 2.2 Typography

Family: `"Inter Variable", Inter, system-ui, -apple-system, "Segoe UI", Roboto, sans-serif`; mono `ui-monospace, "SF Mono", "JetBrains Mono", Menlo, Consolas, monospace` (model ids, slugs, API values only). Base CSS: `font-feature-settings: "cv11", "ss03"; -webkit-font-smoothing: antialiased; text-rendering: optimizeLegibility;`. Sentence case everywhere, no all-caps labels, no letter-spaced eyebrows.

| token | size/line-height | weight | tracking | use |
|---|---|---|---|---|
| display | 28/36 | 650 | -0.02em | auth brand headline only |
| h1 | 24/32 | 650 | -0.015em | page title |
| h2 | 18/28 | 600 | -0.01em | section title |
| h3 | 15/24 | 600 | -0.005em | card title |
| body1 | 14/22 | 400 | 0 | default |
| body2 | 13/20 | 400 | 0 | tables, dense UI, helper text |
| button | 13/20 | 550 | 0 | no text-transform |
| caption | 12/16 | 450 | 0 | meta, captions, axis |
| stat | 28/32 | 600 | -0.02em | stat card value (tabular) |

Tabular rule: any element showing money, ms, tokens, counts, percentages, timestamps gets `font-variant-numeric: tabular-nums` (utility class `.num`, plus applied to TableCell `data-numeric` and Stat value). Numeric table columns are right-aligned, header too. Line length under 72ch for prose (instructions previews).

### 2.3 Spacing, radii, borders, elevation

- Spacing base 4px: MUI `spacing: 4` (so `sx={{p:4}}` = 16px). Scale: 4, 8, 12, 16, 20, 24, 32, 40, 56. Control height 36 (sm 32, lg 40). Table row 40 (compact 32). Page padding 24 (mobile 16). Section gap 24, field gap 16, label-to-field 6.
- Radii (`--radius: 8px` base): xs 4 (chips, kbd, badges), sm 6 (inputs, buttons, menu items), md 8 (cards, tables, popovers), lg 12 (dialogs, command palette), full 999 (avatar, status dot, pills). Do not use one radius for everything.
- Borders over shadows. Cards: 1px border, `box-shadow: none`. Elevation tokens (shadows only for floating layers):
  - e1 menus/popovers/tooltips: light `0 4px 12px rgba(15,15,14,.08), 0 0 0 1px #E2E2DF`; dark `0 8px 24px rgba(0,0,0,.5), 0 0 0 1px #2E2E2B`
  - e2 dialogs/palette: light `0 16px 48px rgba(15,15,14,.16), 0 0 0 1px #E2E2DF`; dark `0 24px 64px rgba(0,0,0,.6), 0 0 0 1px #2E2E2B`
  - sticky headers: 1px bottom border only, appears after scroll.
- Focus ring: `outline: 2px solid var(--vap-focus); outline-offset: 2px;` on `:focus-visible` (never remove outline; inputs: border becomes accent + 3px `color-mix(in srgb, var(--vap-focus) 25%, transparent)` halo, plus the 2px outline is not needed on inputs).

### 2.4 Motion

Durations: instant 90ms (hover colour), fast 150ms (chips, tooltips, focus), base 200ms (menus, drawers, dialogs open), slow 250ms (sidebar collapse, page enter). Max 250ms; no loops except skeleton shimmer (1.4s) and live level meter.
Easings: standard `cubic-bezier(0.2, 0, 0, 1)` (enter/move), exit `cubic-bezier(0.4, 0, 1, 1)` at 120ms, no bounce/spring in admin chrome.
Allowed: opacity, 4px translateY, background/border colour. Forbidden: scroll-triggered entrances, staggered card reveals, hover lift on cards.
Reduced motion: `@media (prefers-reduced-motion: reduce){ *,*::before,*::after{ animation-duration:.01ms!important; animation-iteration-count:1!important; transition-duration:.01ms!important; scroll-behavior:auto!important } }`; level meter then updates without easing, skeleton becomes static tone.

### 2.5 CSS variables (put in `web/src/styles/tokens.css`, import in `main.tsx`; MUI vars `--mui-palette-*` are generated by the theme; these are for the non-MUI bits)

```css
:root{--vap-radius:8px;--vap-ease:cubic-bezier(.2,0,0,1);--vap-d-fast:150ms;--vap-d-base:200ms;--vap-d-slow:250ms;
  --vap-focus:#0B6B69;--vap-sidebar:#F5F5F4;--vap-border:#E2E2DF;--vap-subtle:#F5F5F4;}
[data-mui-color-scheme="dark"]{--vap-focus:#3CC4BE;--vap-sidebar:#0E0E0D;--vap-border:#2E2E2B;--vap-subtle:#222220;}
.num{font-variant-numeric:tabular-nums}
:focus-visible{outline:2px solid var(--vap-focus);outline-offset:2px}
```
(MUI v7 with `cssVariables: { colorSchemeSelector: "data" }` sets `data-mui-color-scheme`.)

## 3. MUI v7 theme plan (`web/src/app/theme.ts`)

Current theme is 4 lines (`colorSchemes: {light:true, dark:true}`, system font). Replace with the below. Install `@fontsource-variable/inter`, import once in `main.tsx` (`import "@fontsource-variable/inter"`). Wrap app in `ThemeProvider` + `CssBaseline` (check `main.tsx` has it; add `defaultMode="system"` and a theme toggle via `useColorScheme`).

```ts
import { createTheme, type Components, type Theme } from "@mui/material/styles";

const FONT = '"Inter Variable", Inter, system-ui, -apple-system, "Segoe UI", Roboto, sans-serif';
const ring = (c: string) => `0 0 0 3px color-mix(in srgb, ${c} 25%, transparent)`;

export const theme = createTheme({
  cssVariables: { colorSchemeSelector: "data" },
  spacing: 4,
  shape: { borderRadius: 8 },
  colorSchemes: {
    light: { palette: {
      primary: { main: "#0B6B69", dark: "#095856", light: "#E6F4F3", contrastText: "#FFFFFF" },
      success: { main: "#1A7F37", light: "#E8F5EC", contrastText: "#FFFFFF" },
      warning: { main: "#8A5A00", light: "#FFF4D6", contrastText: "#FFFFFF" },
      error:   { main: "#C62828", light: "#FDECEC", dark: "#B42318", contrastText: "#FFFFFF" },
      info:    { main: "#0B5CAD", light: "#E7F0FA", contrastText: "#FFFFFF" },
      background: { default: "#FFFFFF", paper: "#FFFFFF" },
      text: { primary: "#191917", secondary: "#5A5A55", disabled: "#8F8F89" },
      divider: "#E2E2DF",
      action: { hover: "#F5F5F4", selected: "#EDEDEB", focus: "#E6F4F3" },
    } },
    dark: { palette: {
      primary: { main: "#3CC4BE", dark: "#63D5CF", light: "#12302F", contrastText: "#0E1413" },
      success: { main: "#4CC26B", light: "#1F2A22", contrastText: "#0E1413" },
      warning: { main: "#E3B341", light: "#2B2412", contrastText: "#0E1413" },
      error:   { main: "#FF6B6B", light: "#2E1A1A", dark: "#E5484D", contrastText: "#0E1413" },
      info:    { main: "#5AA9F0", light: "#16263A", contrastText: "#0E1413" },
      background: { default: "#121211", paper: "#1A1A18" },
      text: { primary: "#ECECEA", secondary: "#A3A39E", disabled: "#6F6F69" },
      divider: "#2E2E2B",
      action: { hover: "#222220", selected: "#2A2A27", focus: "#12302F" },
    } },
  },
  typography: {
    fontFamily: FONT, fontSize: 14,
    h1: { fontSize: "1.5rem", lineHeight: "2rem", fontWeight: 650, letterSpacing: "-0.015em" },
    h2: { fontSize: "1.125rem", lineHeight: "1.75rem", fontWeight: 600, letterSpacing: "-0.01em" },
    h3: { fontSize: "0.9375rem", lineHeight: "1.5rem", fontWeight: 600 },
    h4: { fontSize: "1.5rem", lineHeight: "2rem", fontWeight: 650, letterSpacing: "-0.015em" }, // existing pages use h4 for titles
    subtitle2: { fontSize: "0.8125rem", lineHeight: "1.25rem", fontWeight: 600 },
    body1: { fontSize: "0.875rem", lineHeight: "1.375rem" },
    body2: { fontSize: "0.8125rem", lineHeight: "1.25rem" },
    caption: { fontSize: "0.75rem", lineHeight: "1rem" },
    button: { fontSize: "0.8125rem", lineHeight: "1.25rem", fontWeight: 550, textTransform: "none" },
  },
  components: {
    MuiCssBaseline: { styleOverrides: {
      body: { fontFeatureSettings: '"cv11","ss03"', WebkitFontSmoothing: "antialiased" },
      ":focus-visible": { outline: "2px solid var(--vap-focus)", outlineOffset: 2 },
      "@media (prefers-reduced-motion: reduce)": { "*,*::before,*::after": { animationDuration: "0.01ms !important", transitionDuration: "0.01ms !important" } },
    } },
    MuiButtonBase: { defaultProps: { disableRipple: true } },
    MuiButton: {
      defaultProps: { disableElevation: true },
      styleOverrides: {
        root: { borderRadius: 6, minHeight: 36, padding: "0 14px", transition: "background-color 150ms var(--vap-ease), border-color 150ms var(--vap-ease)" },
        sizeSmall: { minHeight: 32, padding: "0 10px" },
        outlined: ({ theme }) => ({ borderColor: theme.vars.palette.divider, color: theme.vars.palette.text.primary,
          "&:hover": { backgroundColor: theme.vars.palette.action.hover, borderColor: theme.vars.palette.divider } }),
        text: ({ theme }) => ({ color: theme.vars.palette.text.secondary, "&:hover": { backgroundColor: theme.vars.palette.action.hover } }),
      },
    },
    MuiIconButton: { styleOverrides: { root: { borderRadius: 6 } } },
    MuiTextField: { defaultProps: { size: "small", variant: "outlined" } },
    MuiInputLabel: { styleOverrides: { root: { fontSize: "0.8125rem" } } },
    MuiOutlinedInput: { styleOverrides: {
      root: ({ theme }) => ({ borderRadius: 6, backgroundColor: theme.vars.palette.background.paper, minHeight: 36,
        "& .MuiOutlinedInput-notchedOutline": { borderColor: "var(--vap-input-border, #8F8F89)", transition: "border-color 150ms" },
        "&:hover .MuiOutlinedInput-notchedOutline": { borderColor: theme.vars.palette.text.secondary },
        "&.Mui-focused": { boxShadow: ring("var(--vap-focus)") },
        "&.Mui-focused .MuiOutlinedInput-notchedOutline": { borderColor: "var(--vap-focus)", borderWidth: 1 },
      }),
    } },
    MuiTableContainer: { styleOverrides: { root: ({ theme }) => ({ border: `1px solid ${theme.vars.palette.divider}`, borderRadius: 8 }) } },
    MuiTableCell: { styleOverrides: {
      root: ({ theme }) => ({ fontSize: "0.8125rem", padding: "8px 16px", height: 40, borderColor: theme.vars.palette.divider, fontVariantNumeric: "tabular-nums" }),
      head: ({ theme }) => ({ backgroundColor: "var(--vap-subtle)", color: theme.vars.palette.text.secondary, fontWeight: 550, fontSize: "0.75rem" }),
    } },
    MuiTableRow: { styleOverrides: { root: ({ theme }) => ({ "&:last-child td": { borderBottom: 0 },
      "&.Mui-selected, &.Mui-selected:hover": { backgroundColor: theme.vars.palette.primary.light } }) } },
    MuiPaper: { defaultProps: { elevation: 0 }, styleOverrides: { root: { backgroundImage: "none" }, outlined: ({ theme }) => ({ borderColor: theme.vars.palette.divider }) } },
    MuiCard: { defaultProps: { variant: "outlined" }, styleOverrides: { root: { borderRadius: 8 } } },
    MuiDialog: { styleOverrides: { paper: ({ theme }) => ({ borderRadius: 12, border: `1px solid ${theme.vars.palette.divider}`, boxShadow: "0 16px 48px rgba(15,15,14,.16)" }) } },
    MuiDialogTitle: { styleOverrides: { root: { fontSize: "1.125rem", fontWeight: 600, padding: "20px 24px 8px" } } },
    MuiDialogActions: { styleOverrides: { root: { padding: "12px 24px 20px", gap: 8 } } },
    MuiChip: { styleOverrides: {
      root: { borderRadius: 4, height: 22, fontSize: "0.75rem", fontWeight: 500 },
      colorSuccess: ({ theme }) => ({ backgroundColor: theme.vars.palette.success.light, color: theme.vars.palette.success.main }),
      colorWarning: ({ theme }) => ({ backgroundColor: theme.vars.palette.warning.light, color: theme.vars.palette.warning.main }),
      colorError: ({ theme }) => ({ backgroundColor: theme.vars.palette.error.light, color: theme.vars.palette.error.main }),
      colorInfo: ({ theme }) => ({ backgroundColor: theme.vars.palette.info.light, color: theme.vars.palette.info.main }),
      colorPrimary: ({ theme }) => ({ backgroundColor: theme.vars.palette.primary.light, color: theme.vars.palette.primary.main }),
    } },
    MuiTabs: { styleOverrides: { root: { minHeight: 36 }, indicator: { height: 2 } } },
    MuiTab: { styleOverrides: { root: { minHeight: 36, textTransform: "none", fontSize: "0.8125rem", fontWeight: 550, padding: "6px 12px", minWidth: 0 } } },
    MuiTooltip: { defaultProps: { arrow: false, enterDelay: 400 }, styleOverrides: { tooltip: { fontSize: "0.75rem", borderRadius: 6, backgroundColor: "#191917", color: "#FFFFFF", padding: "4px 8px" } } },
    MuiSnackbar: { defaultProps: { anchorOrigin: { vertical: "bottom", horizontal: "right" }, autoHideDuration: 4000 } },
    MuiSnackbarContent: { styleOverrides: { root: { borderRadius: 8, fontSize: "0.8125rem", boxShadow: "0 8px 24px rgba(15,15,14,.18)" } } },
    MuiDrawer: { styleOverrides: { paper: ({ theme }) => ({ backgroundColor: "var(--vap-sidebar)", backgroundImage: "none", borderRight: `1px solid ${theme.vars.palette.divider}` }) } },
    MuiAppBar: { defaultProps: { color: "inherit", elevation: 0 }, styleOverrides: { root: ({ theme }) => ({ backgroundColor: theme.vars.palette.background.default, backgroundImage: "none", borderBottom: `1px solid ${theme.vars.palette.divider}`, color: theme.vars.palette.text.primary }) } },
    MuiAlert: { defaultProps: { variant: "standard" }, styleOverrides: { root: { borderRadius: 8, fontSize: "0.8125rem", alignItems: "center" },
      standardError: ({ theme }) => ({ backgroundColor: theme.vars.palette.error.light, color: theme.vars.palette.text.primary }),
      standardWarning: ({ theme }) => ({ backgroundColor: theme.vars.palette.warning.light, color: theme.vars.palette.text.primary }),
      standardSuccess: ({ theme }) => ({ backgroundColor: theme.vars.palette.success.light, color: theme.vars.palette.text.primary }),
      standardInfo: ({ theme }) => ({ backgroundColor: theme.vars.palette.info.light, color: theme.vars.palette.text.primary }) } },
    MuiAutocomplete: { styleOverrides: { paper: { borderRadius: 8, boxShadow: "0 4px 12px rgba(15,15,14,.08)", border: "1px solid var(--vap-border)" },
      option: { fontSize: "0.8125rem", minHeight: 32, borderRadius: 6, margin: "0 4px" } } },
    MuiMenu: { styleOverrides: { paper: { borderRadius: 8, border: "1px solid var(--vap-border)", boxShadow: "0 4px 12px rgba(15,15,14,.08)" } } },
    MuiMenuItem: { styleOverrides: { root: { fontSize: "0.8125rem", minHeight: 32, borderRadius: 6, margin: "0 4px" } } },
    MuiCheckbox: { defaultProps: { size: "small" }, styleOverrides: { root: { padding: 6, borderRadius: 6 } } },
    MuiRadio: { defaultProps: { size: "small" }, styleOverrides: { root: { padding: 6 } } },
    MuiSwitch: { defaultProps: { size: "small" } },
    MuiLink: { defaultProps: { underline: "hover" }, styleOverrides: { root: ({ theme }) => ({ color: theme.vars.palette.primary.main, fontWeight: 500 }) } },
  } satisfies Components<Omit<Theme, "components" | "palette">>,
});
```

Notes: set `--vap-input-border` to `#8F8F89` (light) / `#6F6F69` (dark) in tokens.css (3:1 non-text). Tooltips are inverted in both modes (dark tooltip on light, switch to `#ECECEA`/`#191917` under the dark scheme via `theme.applyStyles("dark", ...)`). `satisfies` line may need loosening to compile under TS 6; if so drop it. MUI Autocomplete/Select popups get `slotProps.paper` from the global overrides above. Add `declare module "@mui/material/styles"` only if custom palette keys are introduced (they are not).

## 4. App shell

Replace `Layout.tsx` (fixed blue AppBar + 200px drawer, "Voice Agent Admin").

```
+-----------+-----------------------------------------------+
| [V] Workspace v   |  Apps / Support bot / Agents / Triage   [Cmd K] [Save] |
| Search  Ctrl K    +-----------------------------------------------+
| ---------         |  max-width 1200, padding 24                   |
| Build             |                                               |
|  Apps             |                                               |
|  Templates        |                                               |
| Monitor           |                                               |
|  Latency          |                                               |
|  Prices           |                                               |
| (spacer)          |                                               |
| (o) rounak  sun/moon  collapse                                    |
+-----------+-----------------------------------------------+
```

- Sidebar: 240px expanded, 56px collapsed (icon rail with tooltips), 250ms width transition. Background `--vap-sidebar`, 1px right border. Persist collapse in `localStorage["vap.sidebar"]`. Below 900px: temporary Drawer opened by a hamburger in the top bar (swipeable not required).
- Header block (48px): square 24px brand mark (accent bg, white mic glyph from `@mui/icons-material` `GraphicEq`), workspace name "Voice Agent", chevron (non-interactive for now).
- Search row: looks like an input (32px, border, `Search` icon, "Search or jump to..." + `<Kbd>Ctrl K</Kbd>`), opens the palette.
- Nav groups: label (12px, text-tertiary, sentence case "Build", "Monitor"), items 32px tall, radius 6, icon 18px + label 13px/550. Active: bg `action.selected`, text primary, 2px accent bar at left inside the item; hover `action.hover`. Use `NavLink` with `aria-current="page"` (already present via NavLink). Icons: Apps `Apps`, Templates `Description`, Latency `Speed`, Prices `Payments`.
- Bottom: user row (24px initial-avatar circle on `primary.light`, email truncated, `Menu` with email + Log out) and an `IconButton` toggling light/dark/system via `useColorScheme()` (aria-label "Switch to dark theme"), plus collapse button (`KeyboardDoubleArrowLeft`).
- Top bar: 48px, `AppBar position="sticky"`, bottom border. Left: hamburger (mobile) + breadcrumbs (`Breadcrumbs`, 13px, last item text-primary, earlier ones secondary links; separator `/`). Right: page actions slot rendered via React context / portal (`<PageActions>` in each page writes into it) so primary action (Create app, Save) sits top-right consistently.
- Content: `main` with `maxWidth: 1200` (agent editor 1120 + rail), `mx: auto`, `p: 6` (24px), `p: 4` below 600px. Skip link first in DOM: "Skip to content" visible on focus.
- Breadcrumb data: from `useMatches()` with route `handle: { crumb: (data) => string }`; fallback to static labels. Apps -> app name -> agent name.

Command palette (Cmd/Ctrl+K), feasible with MUI only (no cmdk): `Dialog` (radius 12, top-aligned `PaperProps sx={{position:"fixed", top:"15vh", m:0, width:560}}`) + `TextField` + `List`. Scope v1: Navigate (4 routes + each app from `useListAppsQuery`, agents from the loaded app), Create (New app -> opens CreateAppDialog via `?new=1` query param or store flag; New agent in current app when route matches `/apps/:appId`), Theme (toggle). Behaviour: global `keydown` (`(e.metaKey||e.ctrlKey) && e.key==="k"`, preventDefault), filtering by case-insensitive substring over label+keywords, arrow keys move `aria-activedescendant` (combobox pattern: input `role="combobox" aria-expanded aria-controls`, list `role="listbox"`, options `role="option"`), Enter runs, Esc closes (Dialog default), focus returns to trigger. Group headings "Go to", "Create". Empty: "No results for 'x'". Skip fuzzy ranking; `shortcut: substring match only, upgrade to fuzzy when >50 items`. Test: render, press `{Control>}k`, type "lat", Enter, assert navigation to `/latency`.

## 5. Page notes

Common: every page = `PageHeader` (title h1 24/32, optional description 13px secondary, actions right) then content. Wrap tables in `DataTable` (bordered container, sticky head, 40px rows). No page uses `Divider` between sections; use 24-32px gaps and `SectionCard` only when a section has its own save/danger semantics.

- Login/Signup: two columns at >=900px: left 480px form panel (white), right brand panel filling remaining width. Brand panel is the one bold moment of the auth screens: dark `#0E1413` ground with a static decorative waveform (inline SVG of ~40 vertical rounded bars, heights from a fixed array, accent teal `#3CC4BE` at 85% to 25% opacity, no animation) and one line, display type, e.g. "Voice agents your team can ship and measure." plus 3 plain facts (p90 response gap tracked, per-agent cost in INR, Indic languages). No stock illustration, no gradient wash. Form: 360px wide, brand mark + h1 "Sign in", fields 40px (use `size="medium"` here), full-width primary button, link "Create an account". Below 900px the brand panel disappears. Errors: inline `Alert` above fields; field errors via helperText. Autofill: keep `autoComplete`.
- Apps list: PageHeader "Apps" + primary "Create app". Table (Name+slug stacked: name 14/550, slug mono 12px secondary; Agents count right-aligned `.num`; Status `StatusChip` Ready/Not ready with dot; Language; row chevron). Whole row clickable (`onClick` + inner `Link` kept for keyboard/a11y). Loading: 5 `TableSkeleton` rows. Empty (first use, 0 apps): `EmptyState` icon `GraphicEq` 40px in accent-subtle circle, title "No apps yet", body "An app groups the agents that answer calls for one use case.", button "Create app" (+ "Browse templates" text button). Optional later: card grid is rejected; tables scale better.
- App detail: header with app name, StatusChip, slug mono; action "New agent". Tabs: Agents | Settings (general instruction, language, history window) | later Calls. Agents as table: name, role chip (Orchestrator = primary-subtle chip with star icon; Department = neutral), model (mono), voice, status; orchestrator row first. "Not ready" state shows a `Alert severity="warning"` listing what is missing (e.g. "No orchestrator agent") with link.
- Agent editor: two-column grid `minmax(0,720px) 300px`, gap 32. Left: sections as plain headings (h2 + 13px description) separated by 32px, not boxed: Identity (name, slug, role), Prompt (instructions with mono-less textarea, 8 rows min, template apply as `Button size="small" variant="outlined"` row; tone), Language and voice (language chips, TTS model/speaker, pitch/loudness only when supported, sliders with tabular value labels), Model (opens ModelPicker section). Sticky bottom `SaveBar` (56px, border-top, appears only when form dirty: "Unsaved changes" + Discard + Save; hides after save with a Snackbar "Saved"). Danger actions (Make orchestrator, Deactivate) move to an overflow `Menu` in PageHeader plus a "Danger zone" `SectionCard` at the bottom (error-subtle border-left 2px). Right rail (`position: sticky; top: 72px`): `TokenMeter` redesigned: title "Prompt size", big total `stat` 28px tabular, linear stacked bar (4px segments with 2px gaps, chart slots 1-4 for layers general/tone/instructions/other), list rows with colour swatch 8px + layer name + right-aligned tokens, caption "Estimate, tiktoken {encoding}". Counting state: keep last number, show 2px indeterminate line on top (no layout shift). Below 1100px the rail moves above the form as a collapsed `Accordion`-free summary row.
- ModelPicker: comparison table, not a radio list. Columns: radio, Model (name 14/550 + id mono caption), Context (compact: "128K"), Reasoning (chip), Input / Cached / Output (right-aligned, INR per 1M tokens, 2 decimals, header "per 1M tokens" once in caption), TTFT p50 (+ p95 caption; `LatencyPill`: <600ms success, 600-1200 warning, >1200 error each with dot + text; thresholds come from the existing budget config, do not hardcode if the API exposes it), Notes (chips: Beta, Stale, No tools). Sortable headers (`TableSortLabel`, `aria-sort`), default sort by name; sort keys: price out, TTFT p50, context. "Cheapest" and "Fastest" chips on the min row of the visible set. Selected row: accent-subtle background + 2px accent left border. Sticky header, max-height 420 scroll. Unknown price: "-" with tooltip "Price unknown, set it under Prices". Probe button "Measure latency" `size="small"` top-right of the table.
- Templates: split view: list (left, 280px, name + kind chip + 1-line preview, active row selected) and editor/preview (right) at >=900px; stacked below. Empty: "No templates yet" + "Create template". Kind chip: info colour for instructions, neutral for tone.
- Prices: grouped table with group header rows ("Language models", "Speech to text", "Text to speech") using subtle bg and 12px secondary label; price column right-aligned `.num` with human unit in an adjacent muted cell ("INR / 1M tokens", "INR / min", "INR / 1,000 chars") from `UNIT_INFO`; inline edit (existing `PriceRow`) shows pencil on row hover/focus-within, Save/Cancel icon buttons with tooltips; Add price as dialog (not an always-visible form). Staleness: warning chip "Stale".
- Latency dashboard: toolbar (Source, Stage, Days as `ToggleButtonGroup` for days 1/7/30; selects 32px) on one row above content. Stat row: 4 `StatCard`s in `grid-template-columns: repeat(auto-fit, minmax(220px,1fr))`, gap 16; each: label 13px secondary, value `stat` 28px tabular with unit in 14px secondary ("412 ms"), delta/footnote 12px. Over-budget: card border becomes error colour at 40%, value stays text-primary (do not colour large numbers red), a `StatusChip tone="error"` "Over budget" with `ErrorOutline` icon + text sits under the value; keep `data-over-budget="true"` for the existing tests. No data: value "-" and caption "No live data yet". Chart card below: title "TTFT per day", subtitle model id mono; LineChart height 280, series colours slot 1 (p50) / slot 2 (p95) in order, 2px lines, no markers except hover (8px with 2px surface ring), grid horizontal only, axis text 12px, legend top-left plus direct end-labels, budget as dashed error `ChartsReferenceLine` with label "Budget 1,000 ms". Colour via theme: `sx={{ "--series-1": ... }}` or `colors` prop reading `theme.vars`; supply both schemes by passing `colors={isDark ? DARK : LIGHT}` from `useColorScheme`. Table view toggle under the chart ("Show as table") satisfies the relief rule. Table: model, n, TTFT p50/p90/p95, ok rate (right-aligned, tabular), over-budget cells get chip not red text.
- Voice page ("Talk to this app", visual spec only): route `/apps/:appId/talk`. Layout: left 2/3 call console card, right 1/3 "Session" panel (agent in charge, language, timer, latency live values). Console top: header with app name + connection `StatusChip` (Idle / Connecting / Live with pulsing 8px dot, static under reduced motion). Centre: level meter - 48 vertical rounded bars (3px wide, 4px gap, radius 2, min 4px, max 56px) driven by `AnalyserNode`, user mic = accent teal, agent audio = chart slot 1 blue; two rows labelled "You" and "Agent", each with a text label so colour is not the only cue. Main control: 56px circular primary button (mic icon, aria-pressed, "Start call"/"End call", end uses error solid), mute `IconButton`, with `<Kbd>Space</Kbd>` hint. Transcript below: scrollable (`role="log" aria-live="polite"`), bubbles not used; each turn is a row: 12px speaker label ("You", agent name), text 14/22, timestamp tabular secondary right; interim words shown at 60% opacity with caret, finalised words full colour; auto-scroll pinned unless user scrolls up ("Jump to latest" pill). Handoff banner: inline row inserted into transcript (not a toast): info-subtle bg, icon `SwapHoriz`, "Transferred from Triage to Billing - reason", 13px; and sticky `Alert` at console top while the new agent loads. Error: mic permission denied `Alert severity="error"` with instructions. Latency strip in Session panel: last response gap in ms vs budget with `LatencyPill`.

## 6. Component inventory (`web/src/components/`)

| component | props | notes |
|---|---|---|
| `PageHeader` | `title: string; description?: ReactNode; actions?: ReactNode; breadcrumbs?: Crumb[]; status?: ReactNode` | renders h1, 24px bottom margin, wraps actions below 600px |
| `StatCard` | `label: string; value: string; unit?: string; footnote?: string; tone?: "default"\|"error"\|"warning"; loading?: boolean` | `.num` value; error tone adds border+chip+icon text; skeleton when loading |
| `EmptyState` | `icon: ReactNode; title: string; body?: string; action?: ReactNode; secondary?: ReactNode; compact?: boolean` | centred, max-width 360, 48px vertical padding |
| `DataTable<T>` | `columns: {key,header,render,align?,numeric?,sortValue?,width?}[]; rows: T[]; getRowId; onRowClick?; loading?; empty?: ReactNode; stickyHeader?; dense?; selectedId?` | wraps MUI Table; sort state internal; skeleton rows when loading; `aria-sort`; empty slot |
| `StatusChip` | `tone: "success"\|"warning"\|"error"\|"info"\|"neutral"\|"accent"; label: string; icon?: ReactNode; dot?: boolean` | always text + dot/icon |
| `LatencyPill` | `ms: number\|null; budgetMs?: number` | StatusChip wrapper with thresholds, `-` when null |
| `SectionCard` | `title: string; description?: string; actions?: ReactNode; tone?: "default"\|"danger"; children` | border, no shadow, 20px padding |
| `Kbd` | `children: string` | 20px min-height, radius 4, 1px border, 11px mono-less text; announces via `aria-label` on parent |
| `CommandPalette` | `open; onClose` (+ internal commands from router/RTK queries) | see section 4 |
| `TableSkeleton` / `CardSkeleton` / `FormSkeleton` | `rows?: number; columns?: number` | MUI `Skeleton variant="rounded"`, heights match real rows (40px) to avoid layout shift |
| `SaveBar` | `dirty: boolean; saving: boolean; onSave; onDiscard` | sticky bottom, `role="region" aria-label="Unsaved changes"` |
| `Sidebar`, `TopBar`, `PageActions` | see section 4 | |
| `useToast` | `toast(message, {severity?, action?})` | wraps one `Snackbar` provider, queue of 1, 4s, announces via `role="status"`; same verb as the button ("Saved", "Created") |
| `ThemeToggle` | none | `useColorScheme`, cycles system/light/dark |
| `Waveform`, `LevelMeter` | `levels: number[]; tone: "you"\|"agent"` | voice page |

Form layout pattern: labels above fields (MUI floating label is fine for compact but prefer `InputLabel` above for long forms), single column max 560px, helper text 12px secondary, errors replace helper text and add icon, primary action right-aligned in dialogs, left-aligned in pages. Toasts for success of background actions; inline `Alert` for errors tied to a form.

## 7. Accessibility (ratios computed with python3 WCAG relative luminance)

Light (on `#FFFFFF` unless stated): text-primary `#191917` 17.61; text-secondary `#5A5A55` 6.93 (6.36 on `#F5F5F4`); text-tertiary `#6B6B66` 5.36 (4.91 on `#F5F5F4`, 5.13 on `#FAFAF9`); accent text/button `#0B6B69` 6.32 (white on accent 6.32; accent on `#E6F4F3` 5.60); success `#1A7F37` 5.08 (4.52 on `#E8F5EC`); warning `#8A5A00` 5.93 (5.41 on `#FFF4D6`); error `#C62828` 5.62 (4.92 on `#FDECEC`); error solid `#B42318` w/ white 6.57; info `#0B5CAD` 6.67 (5.79 on `#E7F0FA`); input border `#8F8F89` 3.25 (>=3 non-text); decorative border `#E2E2DF`/`#D4D4D0` 1.49 (decor only, never the sole input boundary).
Dark (on `#121211`): text `#ECECEA` 15.85; secondary `#A3A39E` 7.40 (6.88 on `#1A1A18`); tertiary `#8A8A84` 5.40; accent `#3CC4BE` 8.78 (8.16 on surface; `#0E1413` on accent 8.71); success `#4CC26B` 8.24 (6.54 on subtle); warning `#E3B341` 9.63 (7.91 on subtle); error `#FF6B6B` 6.75 (5.92 on subtle); info `#5AA9F0` 7.47; input border `#6F6F69` 3.71; focus ring 8.78.
Charts: categorical dark slots all >=3:1 on dark; light slots 2,3,4,5 below 3:1 (2.88, 2.54, 2.05, 2.54): mandatory legend + direct labels + table view. Do not use warning/yellow text on white in charts.

Checklist (each is a test or a review item):
- [ ] Every interactive element shows `:focus-visible` ring (2px, offset 2px, >=3:1 against adjacent colours); never `outline: none` without replacement.
- [ ] Target size >= 24x24 CSS px (WCAG 2.5.8); sidebar/table icon buttons 32px; mobile primary controls 40px.
- [ ] Status never colour-only (chip text + dot/icon). Over-budget has text.
- [ ] `prefers-reduced-motion` honoured by CssBaseline override; skeleton shimmer and live-dot pulse stop.
- [ ] Skip link; landmarks: `nav` (sidebar, aria-label "Main"), `main`, `header`; one `h1` per page; breadcrumb `nav aria-label="Breadcrumb"` with `aria-current` on last.
- [ ] Palette dialog: focus trapped, Esc closes, focus returns, combobox/listbox ARIA, arrow keys; `Ctrl/Cmd+K` does not fire inside IME or when a dialog is open already (ignore if `e.defaultPrevented`).
- [ ] Tables: `aria-label`, `scope="col"`, sortable headers are buttons with `aria-sort`; clickable rows keep a real link for keyboard.
- [ ] Forms: every input has a programmatic label; errors via `aria-describedby` (MUI helperText does this); autocomplete attributes on auth.
- [ ] Live regions: toasts `role="status"`, transcript `role="log"`, token meter value `aria-live="polite"` (debounced, announced only when settled).
- [ ] Charts: `title`/`desc`, table alternative, legend, no dual axes.
- [ ] Zoom 200% and 320px width: no horizontal page scroll (tables scroll inside container).
- [ ] Dark/light both pass (run the ratio script's cases in a vitest `contrast.test.ts` over `theme.colorSchemes` so palette edits cannot regress).

## 8. Implementation order (each step ships alone; gate = `cd web && npm run lint && npm run typecheck && npm test -- --run && npm run build`)

1. Tokens + theme: add `@fontsource-variable/inter`, `styles/tokens.css`, new `theme.ts`, `CssBaseline`, `defaultMode="system"`. Accept: existing tests green; `getComputedStyle(document.body).fontFamily` contains Inter (jsdom test on theme object: `theme.typography.fontFamily`); `contrast.test.ts` asserts the ratios in section 7 (>=4.5 text pairs, >=3 non-text); build has no new warnings. Visual: all buttons 36px, no uppercase labels, no coloured app bar, tables bordered with grey header row.
2. Primitives: `StatusChip`, `Kbd`, `EmptyState`, `PageHeader`, `StatCard`, skeletons, `DataTable` with unit tests (renders, empty slot, sort toggles `aria-sort`, loading rows count). Accept: tests green; none imported by pages yet (no behaviour change).
3. App shell: new `Layout` (Sidebar + TopBar + breadcrumbs + `ThemeToggle` + collapse + mobile drawer). Accept: tests: nav links have `aria-current="page"` on active route, toggle changes `data-mui-color-scheme`, collapse persists to localStorage, `main` has max-width 1200, skip link is first focusable; Log out still dispatches `logout`.
4. Adopt primitives page by page, one commit each, keeping existing test queries (`aria-label`s, `data-over-budget`): Apps (+EmptyState/skeleton), Prices (grouped), Templates, Latency (StatCard, chart colours, budget line, table toggle), App detail. Accept per page: existing tests pass + new test for empty and loading states; DOM: exactly one h1, table has `aria-label`, numeric cells have `.num`/tabular class.
5. Agent editor: sections layout, `SaveBar`, danger menu, redesigned `TokenMeter` rail (sticky `top: 72`). Accept: `AgentEditorPage.test.tsx` still green; Save bar absent when pristine and present after typing; rail `aside` has `aria-label="Token meter"` (keep) and total is announced.
6. ModelPicker comparison table with sort + LatencyPill + cheapest/fastest chips. Accept: `ModelPicker.test.tsx` green; sort by price reorders rows; radio selection unchanged.
7. Auth split layout with brand panel (SVG waveform static). Accept: Login/Signup tests green; panel `aria-hidden="true"` and hidden under 900px (`display: {xs:"none", md:"flex"}`).
8. Command palette + `useToast`. Accept: tests for Ctrl+K open, filter, Enter navigates, Esc restores focus; toast shows verb matching button.
9. Voice page UI shell behind its route when the backend exists: `LevelMeter` + transcript with mocked props first. Accept: component tests with fake `levels`, `role="log"`, handoff row renders; reduced-motion CSS present.
10. Polish pass: run Lighthouse a11y manually (target >=95), keyboard-only walkthrough of every page, check light/dark of each page, 320px width.

Deferred / not done here: custom Inter Display for headings (Linear-style, extra font file), fuzzy search library, virtualised tables (needed above ~500 rows), per-chart theme tokens for `@mui/x-charts` beyond the `colors` prop.
