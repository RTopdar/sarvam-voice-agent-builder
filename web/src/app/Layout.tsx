// Signed-in app shell: sticky sidebar on desktop, drawer on mobile, top bar, command palette and the routed page.
import { Box, Drawer, useMediaQuery, type Theme } from "@mui/material";
import { Suspense, useState } from "react";
import { Outlet, useLocation } from "react-router";
import { CommandPalette, usePaletteShortcut } from "../components/CommandPalette";
import { Sidebar, SidebarContent, useSidebarCollapsed } from "./Sidebar";
import { TopBar } from "./TopBar";

/** The signed-in shell the router renders around every admin page. */
export function Layout() {
  const [collapsed, toggle] = useSidebarCollapsed();
  const [mobileOpen, setMobileOpen] = useState(false);
  const mobile = useMediaQuery((t: Theme) => t.breakpoints.down("md"));
  const [palette, setPalette] = useState(false);
  usePaletteShortcut(palette, setPalette);
  const { pathname } = useLocation();

  return (
    <Box sx={{ display: "flex", minHeight: "100vh" }}>
      {/* First tab stop: lets keyboard users skip the navigation. It stays off-screen until focused. */}
      <Box component="a" href="#main-content" sx={{ position: "absolute", left: 8, top: -48, zIndex: 2000, bgcolor: "background.paper", color: "text.primary", px: 3, py: 2, borderRadius: "6px", border: "1px solid var(--vap-border)", "&:focus": { top: 8 } }}>
        Skip to content
      </Box>
      {mobile ? (
        <Drawer open={mobileOpen} onClose={() => setMobileOpen(false)} slotProps={{ paper: { sx: { width: 240 } } }}>
          <SidebarContent collapsed={false} onNavigate={() => setMobileOpen(false)} onSearch={() => { setMobileOpen(false); setPalette(true); }} />
        </Drawer>
      ) : (
        <Sidebar collapsed={collapsed} onToggle={toggle} onSearch={() => setPalette(true)} />
      )}
      <Box sx={{ flex: 1, minWidth: 0 }}>
        <TopBar pathname={pathname} onMenu={mobile ? () => setMobileOpen(true) : undefined} />
        <Box component="main" id="main-content" tabIndex={-1} sx={{ maxWidth: 1200, mx: "auto", p: { xs: 4, sm: 6 }, outline: "none" }}>
          <Suspense fallback={null}>
            <Outlet />
          </Suspense>
        </Box>
      </Box>
      <CommandPalette open={palette} onClose={() => setPalette(false)} />
    </Box>
  );
}
