import { AppBar, Box, Drawer, IconButton, List, ListItemButton, ListItemText, Menu, MenuItem, Toolbar, Typography } from "@mui/material";
import AccountCircle from "@mui/icons-material/AccountCircle";
import { Suspense, useState } from "react";
import { NavLink, Outlet } from "react-router";
import { loggedOut } from "../features/auth/authSlice";
import { useAppDispatch, useAppSelector } from "./hooks";

const WIDTH = 200;
const NAV = [
  { to: "/apps", label: "Apps" },
  { to: "/templates", label: "Templates" },
  { to: "/prices", label: "Prices" },
  { to: "/latency", label: "Latency" },
];

export function Layout() {
  const dispatch = useAppDispatch();
  const email = useAppSelector((s) => s.auth.user?.email);
  const [anchor, setAnchor] = useState<HTMLElement | null>(null);

  return (
    <Box sx={{ display: "flex" }}>
      <AppBar position="fixed" sx={{ zIndex: (t) => t.zIndex.drawer + 1 }}>
        <Toolbar>
          <Typography variant="h6" sx={{ flexGrow: 1 }}>Voice Agent Admin</Typography>
          <IconButton color="inherit" aria-label="User menu" onClick={(e) => setAnchor(e.currentTarget)}>
            <AccountCircle />
          </IconButton>
          <Menu anchorEl={anchor} open={!!anchor} onClose={() => setAnchor(null)}>
            <MenuItem disabled>{email}</MenuItem>
            <MenuItem onClick={() => dispatch(loggedOut())}>Log out</MenuItem>
          </Menu>
        </Toolbar>
      </AppBar>
      <Drawer variant="permanent" sx={{ width: WIDTH, "& .MuiDrawer-paper": { width: WIDTH } }}>
        <Toolbar />
        <List component="nav">
          {NAV.map((n) => (
            <ListItemButton key={n.to} component={NavLink} to={n.to}>
              <ListItemText primary={n.label} />
            </ListItemButton>
          ))}
        </List>
      </Drawer>
      <Box component="main" sx={{ flexGrow: 1, p: 3 }}>
        <Toolbar />
        <Suspense fallback={null}>
          <Outlet />
        </Suspense>
      </Box>
    </Box>
  );
}
