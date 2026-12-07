// MUI theme for the admin UI: light and dark palettes, typography, and component defaults that use the --vap-* CSS variables from tokens.css.
import { createTheme, type Components, type Theme } from "@mui/material/styles";

const FONT = '"Inter Variable", Inter, system-ui, -apple-system, "Segoe UI", Roboto, sans-serif';
const ring = (c: string) => `0 0 0 3px color-mix(in srgb, ${c} 25%, transparent)`;
const E1 = "0 4px 12px rgba(15,15,14,.08)";

// theme.vars is always set with cssVariables: true.
const pal = (t: Theme) => t.vars!.palette;

const components: Components<Theme> = {
  MuiCssBaseline: {
    styleOverrides: {
      body: { fontFeatureSettings: '"cv11","ss03"', WebkitFontSmoothing: "antialiased", textRendering: "optimizeLegibility" },
      // Users who ask for reduced motion get transitions and animations cut to effectively zero.
      "@media (prefers-reduced-motion: reduce)": {
        "*,*::before,*::after": { animationDuration: "0.01ms !important", animationIterationCount: "1 !important", transitionDuration: "0.01ms !important", scrollBehavior: "auto !important" },
      },
    },
  },
  MuiButtonBase: { defaultProps: { disableRipple: true } },
  MuiButton: {
    defaultProps: { disableElevation: true },
    styleOverrides: {
      root: { borderRadius: 6, minHeight: 36, padding: "0 14px", transition: "background-color 150ms var(--vap-ease), border-color 150ms var(--vap-ease)" },
      sizeSmall: { minHeight: 32, padding: "0 10px" },
      outlined: ({ theme }) => ({
        borderColor: pal(theme).divider, color: pal(theme).text.primary,
        "&:hover": { backgroundColor: pal(theme).action.hover, borderColor: pal(theme).divider },
      }),
      text: ({ theme }) => ({ color: pal(theme).text.secondary, "&:hover": { backgroundColor: pal(theme).action.hover } }),
    },
  },
  MuiIconButton: { styleOverrides: { root: { borderRadius: 6 } } },
  MuiTextField: { defaultProps: { size: "small", variant: "outlined" } },
  MuiInputLabel: { styleOverrides: { root: { fontSize: "0.8125rem" } } },
  MuiOutlinedInput: {
    styleOverrides: {
      root: ({ theme }) => ({
        borderRadius: 6, backgroundColor: pal(theme).background.paper, minHeight: 36,
        "& .MuiOutlinedInput-notchedOutline": { borderColor: "var(--vap-input-border)", transition: "border-color 150ms" },
        "&:hover .MuiOutlinedInput-notchedOutline": { borderColor: pal(theme).text.secondary },
        "&.Mui-focused": { boxShadow: ring("var(--vap-focus)") },
        "&.Mui-focused .MuiOutlinedInput-notchedOutline": { borderColor: "var(--vap-focus)", borderWidth: 1 },
      }),
    },
  },
  MuiTableContainer: { styleOverrides: { root: ({ theme }) => ({ border: `1px solid ${pal(theme).divider}`, borderRadius: 8 }) } },
  MuiTableCell: {
    styleOverrides: {
      root: ({ theme }) => ({ fontSize: "0.8125rem", padding: "8px 16px", height: 40, borderColor: pal(theme).divider, fontVariantNumeric: "tabular-nums" }),
      head: ({ theme }) => ({ backgroundColor: "var(--vap-subtle)", color: pal(theme).text.secondary, fontWeight: 550, fontSize: "0.75rem" }),
    },
  },
  MuiTableRow: {
    styleOverrides: {
      root: ({ theme }) => ({
        "&:last-child td": { borderBottom: 0 },
        "&.Mui-selected, &.Mui-selected:hover": { backgroundColor: pal(theme).primary.light },
      }),
    },
  },
  MuiPaper: {
    defaultProps: { elevation: 0 },
    styleOverrides: { root: { backgroundImage: "none" }, outlined: ({ theme }) => ({ borderColor: pal(theme).divider }) },
  },
  MuiCard: { defaultProps: { variant: "outlined" }, styleOverrides: { root: { borderRadius: 8 } } },
  MuiDialog: {
    styleOverrides: {
      paper: ({ theme }) => ({
        borderRadius: 12, border: `1px solid ${pal(theme).divider}`, boxShadow: "0 16px 48px rgba(15,15,14,.16)",
        ...theme.applyStyles("dark", { boxShadow: "0 24px 64px rgba(0,0,0,.6)" }),
      }),
    },
  },
  MuiDialogTitle: { styleOverrides: { root: { fontSize: "1.125rem", fontWeight: 600, padding: "20px 24px 8px" } } },
  MuiDialogActions: { styleOverrides: { root: { padding: "12px 24px 20px", gap: 8 } } },
  MuiChip: {
    styleOverrides: {
      root: { borderRadius: 4, height: 22, fontSize: "0.75rem", fontWeight: 500 },
      colorSuccess: ({ theme }) => ({ backgroundColor: pal(theme).success.light, color: pal(theme).success.main }),
      colorWarning: ({ theme }) => ({ backgroundColor: pal(theme).warning.light, color: pal(theme).warning.main }),
      colorError: ({ theme }) => ({ backgroundColor: pal(theme).error.light, color: pal(theme).error.main }),
      colorInfo: ({ theme }) => ({ backgroundColor: pal(theme).info.light, color: pal(theme).info.main }),
      colorPrimary: ({ theme }) => ({ backgroundColor: pal(theme).primary.light, color: pal(theme).primary.main }),
    },
  },
  MuiTabs: { styleOverrides: { root: { minHeight: 36 }, indicator: { height: 2 } } },
  MuiTab: { styleOverrides: { root: { minHeight: 36, textTransform: "none", fontSize: "0.8125rem", fontWeight: 550, padding: "6px 12px", minWidth: 0 } } },
  MuiTooltip: {
    defaultProps: { arrow: false, enterDelay: 400 },
    styleOverrides: {
      tooltip: ({ theme }) => ({
        fontSize: "0.75rem", borderRadius: 6, backgroundColor: "#191917", color: "#FFFFFF", padding: "4px 8px",
        ...theme.applyStyles("dark", { backgroundColor: "#ECECEA", color: "#191917" }),
      }),
    },
  },
  MuiSnackbar: { defaultProps: { anchorOrigin: { vertical: "bottom", horizontal: "right" }, autoHideDuration: 4000 } },
  MuiSnackbarContent: { styleOverrides: { root: { borderRadius: 8, fontSize: "0.8125rem", boxShadow: "0 8px 24px rgba(15,15,14,.18)" } } },
  MuiDrawer: {
    styleOverrides: {
      paper: ({ theme }) => ({ backgroundColor: "var(--vap-sidebar)", backgroundImage: "none", borderRight: `1px solid ${pal(theme).divider}` }),
    },
  },
  MuiAppBar: {
    defaultProps: { color: "inherit", elevation: 0 },
    styleOverrides: {
      root: ({ theme }) => ({
        backgroundColor: pal(theme).background.default, backgroundImage: "none",
        borderBottom: `1px solid ${pal(theme).divider}`, color: pal(theme).text.primary,
      }),
    },
  },
  MuiAlert: {
    defaultProps: { variant: "standard" },
    styleOverrides: {
      root: { borderRadius: 8, fontSize: "0.8125rem", alignItems: "center" },
      standardError: ({ theme }) => ({ backgroundColor: pal(theme).error.light, color: pal(theme).text.primary }),
      standardWarning: ({ theme }) => ({ backgroundColor: pal(theme).warning.light, color: pal(theme).text.primary }),
      standardSuccess: ({ theme }) => ({ backgroundColor: pal(theme).success.light, color: pal(theme).text.primary }),
      standardInfo: ({ theme }) => ({ backgroundColor: pal(theme).info.light, color: pal(theme).text.primary }),
    },
  },
  MuiAutocomplete: {
    styleOverrides: {
      paper: { borderRadius: 8, boxShadow: E1, border: "1px solid var(--vap-border)" },
      option: { fontSize: "0.8125rem", minHeight: 32, borderRadius: 6, margin: "0 4px" },
    },
  },
  MuiMenu: { styleOverrides: { paper: { borderRadius: 8, border: "1px solid var(--vap-border)", boxShadow: E1 } } },
  MuiMenuItem: { styleOverrides: { root: { fontSize: "0.8125rem", minHeight: 32, borderRadius: 6, margin: "0 4px" } } },
  MuiCheckbox: { defaultProps: { size: "small" }, styleOverrides: { root: { padding: 6, borderRadius: 6 } } },
  MuiRadio: { defaultProps: { size: "small" }, styleOverrides: { root: { padding: 6 } } },
  MuiSwitch: { defaultProps: { size: "small" } },
  MuiLink: { defaultProps: { underline: "hover" }, styleOverrides: { root: ({ theme }) => ({ color: pal(theme).primary.main, fontWeight: 500 }) } },
};

/** The MUI theme used by main.tsx: colour schemes, typography, spacing and the component overrides above. */
export const theme = createTheme({
  // Matches the data-mui-color-scheme attribute that tokens.css uses for its dark values.
  cssVariables: { colorSchemeSelector: '[data-mui-color-scheme="%s"]' },
  spacing: 4,
  shape: { borderRadius: 8 },
  colorSchemes: {
    light: {
      palette: {
        primary: { main: "#0B6B69", dark: "#095856", light: "#E6F4F3", contrastText: "#FFFFFF" },
        success: { main: "#1A7F37", light: "#E8F5EC", contrastText: "#FFFFFF" },
        warning: { main: "#8A5A00", light: "#FFF4D6", contrastText: "#FFFFFF" },
        error: { main: "#C62828", light: "#FDECEC", dark: "#B42318", contrastText: "#FFFFFF" },
        info: { main: "#0B5CAD", light: "#E7F0FA", contrastText: "#FFFFFF" },
        background: { default: "#FFFFFF", paper: "#FFFFFF" },
        text: { primary: "#191917", secondary: "#5A5A55", disabled: "#8F8F89" },
        divider: "#E2E2DF",
        action: { hover: "#F5F5F4", selected: "#EDEDEB", focus: "#E6F4F3" },
      },
    },
    dark: {
      palette: {
        primary: { main: "#3CC4BE", dark: "#63D5CF", light: "#12302F", contrastText: "#0E1413" },
        success: { main: "#4CC26B", light: "#1F2A22", contrastText: "#0E1413" },
        warning: { main: "#E3B341", light: "#2B2412", contrastText: "#0E1413" },
        error: { main: "#FF6B6B", light: "#2E1A1A", dark: "#E5484D", contrastText: "#0E1413" },
        info: { main: "#5AA9F0", light: "#16263A", contrastText: "#0E1413" },
        background: { default: "#121211", paper: "#1A1A18" },
        text: { primary: "#ECECEA", secondary: "#A3A39E", disabled: "#6F6F69" },
        divider: "#2E2E2B",
        action: { hover: "#222220", selected: "#2A2A27", focus: "#12302F" },
      },
    },
  },
  typography: {
    fontFamily: FONT,
    fontSize: 14,
    h1: { fontSize: "1.5rem", lineHeight: "2rem", fontWeight: 650, letterSpacing: "-0.015em" },
    h2: { fontSize: "1.125rem", lineHeight: "1.75rem", fontWeight: 600, letterSpacing: "-0.01em" },
    h3: { fontSize: "0.9375rem", lineHeight: "1.5rem", fontWeight: 600 },
    h4: { fontSize: "1.5rem", lineHeight: "2rem", fontWeight: 650, letterSpacing: "-0.015em" },
    h6: { fontSize: "1.125rem", lineHeight: "1.75rem", fontWeight: 600, letterSpacing: "-0.01em" },
    subtitle2: { fontSize: "0.8125rem", lineHeight: "1.25rem", fontWeight: 600 },
    body1: { fontSize: "0.875rem", lineHeight: "1.375rem" },
    body2: { fontSize: "0.8125rem", lineHeight: "1.25rem" },
    caption: { fontSize: "0.75rem", lineHeight: "1rem" },
    button: { fontSize: "0.8125rem", lineHeight: "1.25rem", fontWeight: 550, textTransform: "none" },
  },
  components,
});

/** Theme toggle cycle: system, light, dark. */
export const NEXT_MODE = { system: "light", light: "dark", dark: "system" } as const;
