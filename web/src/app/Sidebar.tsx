// Navigation sidebar: grouped page links, the search trigger, the user menu and a collapsible rail whose state is kept in localStorage.
import Apps from "@mui/icons-material/Apps";
import Description from "@mui/icons-material/Description";
import Forum from "@mui/icons-material/Forum";
import GraphicEq from "@mui/icons-material/GraphicEq";
import KeyboardDoubleArrowLeft from "@mui/icons-material/KeyboardDoubleArrowLeft";
import Mic from "@mui/icons-material/Mic";
import Payments from "@mui/icons-material/Payments";
import Search from "@mui/icons-material/Search";
import Speed from "@mui/icons-material/Speed";
import { Avatar, Box, ButtonBase, IconButton, ListItemButton, Menu, MenuItem, Tooltip, Typography } from "@mui/material";
import { useState, type ReactNode } from "react";
import { NavLink } from "react-router";
import { Kbd } from "../components/Kbd";
import { logout } from "../features/auth/authApi";
import { useAppDispatch, useAppSelector } from "./hooks";
import { ThemeToggle } from "./ThemeToggle";

// macOS shows the Command glyph for the palette shortcut; other platforms show Ctrl.
const SHORTCUT = /Mac/i.test(navigator.platform) ? "⌘ K" : "Ctrl K";
/** localStorage key that remembers whether the sidebar is collapsed. */
export const SIDEBAR_KEY = "vap.sidebar";
const GROUPS: { label: string; items: { to: string; label: string; icon: ReactNode }[] }[] = [
  { label: "Build", items: [
    { to: "/apps", label: "Apps", icon: <Apps fontSize="small" /> },
    { to: "/templates", label: "Templates", icon: <Description fontSize="small" /> },
  ] },
  { label: "Try", items: [
    { to: "/talk", label: "Talk to an agent", icon: <Mic fontSize="small" /> },
  ] },
  { label: "Monitor", items: [
    { to: "/conversations", label: "Conversations", icon: <Forum fontSize="small" /> },
    { to: "/latency", label: "Latency", icon: <Speed fontSize="small" /> },
    { to: "/prices", label: "Prices", icon: <Payments fontSize="small" /> },
  ] },
];

/** Whether the sidebar is collapsed, persisted under SIDEBAR_KEY, and a function that flips it. */
export function useSidebarCollapsed() {
  const [collapsed, set] = useState(() => localStorage.getItem(SIDEBAR_KEY) === "collapsed");
  const toggle = () => set((c) => {
    localStorage.setItem(SIDEBAR_KEY, c ? "expanded" : "collapsed");
    return !c;
  });
  return [collapsed, toggle] as const;
}

function UserRow({ collapsed }: { collapsed: boolean }) {
  const dispatch = useAppDispatch();
  const email = useAppSelector((s) => s.auth.user?.email) ?? "";
  const [anchor, setAnchor] = useState<HTMLElement | null>(null);
  return (
    <>
      <ButtonBase aria-label="User menu" onClick={(e) => setAnchor(e.currentTarget)}
        sx={{ flex: 1, minWidth: 0, gap: 2, p: 1, borderRadius: "6px", justifyContent: "flex-start", "&:hover": { bgcolor: "action.hover" } }}>
        <Avatar sx={{ width: 24, height: 24, fontSize: 12, bgcolor: "primary.light", color: "primary.main" }}>{email.charAt(0).toUpperCase()}</Avatar>
        {!collapsed && <Typography variant="body2" noWrap>{email}</Typography>}
      </ButtonBase>
      <Menu anchorEl={anchor} open={!!anchor} onClose={() => setAnchor(null)}>
        <MenuItem disabled>{email}</MenuItem>
        <MenuItem onClick={() => dispatch(logout())}>Log out</MenuItem>
      </Menu>
    </>
  );
}

/** Sidebar body, shared by the desktop rail and the mobile drawer. `collapsed` hides the labels; `onNavigate` and `onSearch` let the drawer close itself. */
export function SidebarContent({ collapsed, onToggle, onSearch, onNavigate }: {
  collapsed: boolean; onToggle?: () => void; onSearch?: () => void; onNavigate?: () => void;
}) {
  return (
    <Box sx={{ display: "flex", flexDirection: "column", height: "100%", p: 2, gap: 2 }}>
      <Box sx={{ display: "flex", alignItems: "center", gap: 2, height: 48, px: 1 }}>
        <Box aria-hidden sx={{ width: 24, height: 24, flexShrink: 0, borderRadius: "4px", display: "grid", placeItems: "center", bgcolor: "primary.main", color: "primary.contrastText" }}>
          <GraphicEq sx={{ fontSize: 16 }} />
        </Box>
        {!collapsed && <Typography variant="subtitle2" noWrap>Voice Agent</Typography>}
      </Box>
      {onSearch && (
        <Tooltip title={collapsed ? "Search or jump to" : ""} placement="right">
          <ButtonBase onClick={onSearch} aria-label="Search or jump to" aria-keyshortcuts="Control+K Meta+K"
            sx={{ height: 32, px: collapsed ? 0 : 2, gap: 2, justifyContent: collapsed ? "center" : "flex-start", borderRadius: "6px", border: "1px solid var(--vap-border)", color: "text.secondary", fontSize: 13 }}>
            <Search fontSize="small" />
            {!collapsed && <><Box sx={{ flex: 1, textAlign: "left" }}>Search or jump to...</Box><Kbd>{SHORTCUT}</Kbd></>}
          </ButtonBase>
        </Tooltip>
      )}
      <Box component="nav" aria-label="Main" sx={{ flex: 1, overflowY: "auto" }}>
        {GROUPS.map((g) => (
          <Box key={g.label} sx={{ mb: 3 }}>
            {!collapsed && <Typography variant="caption" color="text.secondary" sx={{ px: 2, display: "block", mb: 1 }}>{g.label}</Typography>}
            {g.items.map((n) => (
              <Tooltip key={n.to} title={collapsed ? n.label : ""} placement="right">
                <ListItemButton component={NavLink} to={n.to} onClick={onNavigate} aria-label={n.label}
                  sx={{ minHeight: 32, borderRadius: "6px", gap: 2, px: 2, py: 0, mb: "2px", position: "relative", justifyContent: collapsed ? "center" : "flex-start",
                    fontSize: 13, fontWeight: 550, color: "text.secondary",
                    "&.active": { bgcolor: "action.selected", color: "text.primary", "&::before": { content: '""', position: "absolute", left: 0, top: 6, bottom: 6, width: 2, borderRadius: 1, bgcolor: "primary.main" } } }}>
                  {n.icon}
                  {!collapsed && n.label}
                </ListItemButton>
              </Tooltip>
            ))}
          </Box>
        ))}
      </Box>
      <Box sx={{ display: "flex", flexDirection: collapsed ? "column" : "row", alignItems: "center", gap: 1 }}>
        <UserRow collapsed={collapsed} />
        <ThemeToggle />
        {onToggle && (
          <Tooltip title={collapsed ? "Expand sidebar" : "Collapse sidebar"} placement="right">
            <IconButton aria-label={collapsed ? "Expand sidebar" : "Collapse sidebar"} aria-expanded={!collapsed} onClick={onToggle} sx={{ width: 32, height: 32 }}>
              <KeyboardDoubleArrowLeft fontSize="small" sx={{ transform: collapsed ? "rotate(180deg)" : "none", transition: "transform 250ms var(--vap-ease)" }} />
            </IconButton>
          </Tooltip>
        )}
      </Box>
    </Box>
  );
}

/** Desktop sidebar: a sticky column that is 240 px wide, or a 56 px icon rail when collapsed. */
export function Sidebar({ collapsed, onToggle, onSearch }: { collapsed: boolean; onToggle: () => void; onSearch?: () => void }) {
  return (
    <Box component="aside" sx={{ position: "sticky", top: 0, height: "100vh", flexShrink: 0, width: collapsed ? 56 : 240, overflow: "hidden",
      bgcolor: "var(--vap-sidebar)", borderRight: "1px solid var(--vap-border)", transition: "width 250ms var(--vap-ease)" }}>
      <SidebarContent collapsed={collapsed} onToggle={onToggle} onSearch={onSearch} />
    </Box>
  );
}
