import { Box, Drawer, useMediaQuery, type Theme } from "@mui/material";
import { Suspense, useState } from "react";
import { Outlet, useLocation } from "react-router";
import { Sidebar, SidebarContent, useSidebarCollapsed } from "./Sidebar";
import { TopBar } from "./TopBar";

export function Layout() {
  const [collapsed, toggle] = useSidebarCollapsed();
  const [mobileOpen, setMobileOpen] = useState(false);
  const mobile = useMediaQuery((t: Theme) => t.breakpoints.down("md"));
  const { pathname } = useLocation();

  return (
    <Box sx={{ display: "flex", minHeight: "100vh" }}>
      <Box component="a" href="#main-content" sx={{ position: "absolute", left: 8, top: -48, zIndex: 2000, bgcolor: "background.paper", color: "text.primary", px: 3, py: 2, borderRadius: "6px", border: "1px solid var(--vap-border)", "&:focus": { top: 8 } }}>
        Skip to content
      </Box>
      {mobile ? (
        <Drawer open={mobileOpen} onClose={() => setMobileOpen(false)} slotProps={{ paper: { sx: { width: 240 } } }}>
          <SidebarContent collapsed={false} onNavigate={() => setMobileOpen(false)} />
        </Drawer>
      ) : (
        <Sidebar collapsed={collapsed} onToggle={toggle} />
      )}
      <Box sx={{ flex: 1, minWidth: 0 }}>
        <TopBar pathname={pathname} onMenu={mobile ? () => setMobileOpen(true) : undefined} />
        <Box component="main" id="main-content" tabIndex={-1} sx={{ maxWidth: 1200, mx: "auto", p: { xs: 4, sm: 6 }, outline: "none" }}>
          <Suspense fallback={null}>
            <Outlet />
          </Suspense>
        </Box>
      </Box>
    </Box>
  );
}
