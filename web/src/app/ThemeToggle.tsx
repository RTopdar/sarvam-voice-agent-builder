import DarkMode from "@mui/icons-material/DarkMode";
import LightMode from "@mui/icons-material/LightMode";
import SettingsBrightness from "@mui/icons-material/SettingsBrightness";
import { IconButton, Tooltip, useColorScheme } from "@mui/material";

const NEXT = { system: "light", light: "dark", dark: "system" } as const;
const ICON = { system: <SettingsBrightness fontSize="small" />, light: <LightMode fontSize="small" />, dark: <DarkMode fontSize="small" /> };

/** Cycles system, light, dark. MUI persists the choice in localStorage ("mui-mode"). */
export function ThemeToggle() {
  const { mode, setMode } = useColorScheme();
  if (!mode) return null;
  const next = NEXT[mode];
  const label = `Switch to ${next} theme`;
  return (
    <Tooltip title={label}>
      <IconButton aria-label={label} onClick={() => setMode(next)} sx={{ width: 32, height: 32 }}>{ICON[mode]}</IconButton>
    </Tooltip>
  );
}
