// Icon button that cycles the colour scheme (system, light, dark) through MUI's color scheme state.
import DarkMode from "@mui/icons-material/DarkMode";
import LightMode from "@mui/icons-material/LightMode";
import SettingsBrightness from "@mui/icons-material/SettingsBrightness";
import { IconButton, Tooltip, useColorScheme } from "@mui/material";
import { NEXT_MODE } from "./theme";

const ICON = { system: <SettingsBrightness fontSize="small" />, light: <LightMode fontSize="small" />, dark: <DarkMode fontSize="small" /> };

/** Cycles system, light, dark. MUI persists the choice in localStorage ("mui-mode"). */
export function ThemeToggle() {
  const { mode, setMode } = useColorScheme();
  if (!mode) return null;
  const next = NEXT_MODE[mode];
  const label = `Switch to ${next} theme`;
  return (
    <Tooltip title={label}>
      <IconButton aria-label={label} onClick={() => setMode(next)} sx={{ width: 32, height: 32 }}>{ICON[mode]}</IconButton>
    </Tooltip>
  );
}
