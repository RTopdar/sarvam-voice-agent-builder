// Sticky top bar: breadcrumbs derived from the current route, plus a menu button on small screens that opens the drawer.
import MenuIcon from "@mui/icons-material/Menu";
import { AppBar, Breadcrumbs, IconButton, Link, Toolbar, Typography } from "@mui/material";
import { Link as RouterLink, useMatches } from "react-router";
import { useGetAgentQuery } from "../features/agents/agentsApi";
import { useGetAppQuery } from "../features/apps/appsApi";

const ROOT: Record<string, string> = { apps: "Apps", talk: "Talk to an agent", templates: "Templates", prices: "Prices", latency: "Latency" };

type Crumb = { label: string; to?: string };

function useCrumbs(pathname: string, params: Record<string, string | undefined>): Crumb[] {
  const { appId, agentId } = params;
  const app = useGetAppQuery(appId ?? "", { skip: !appId });
  const agent = useGetAgentQuery(agentId ?? "", { skip: !agentId });
  const first = pathname.split("/")[1] ?? "";
  const crumbs: Crumb[] = [{ label: ROOT[first] ?? "Page", to: `/${first}` }];
  if (appId) {
    crumbs.push({ label: app.data?.name ?? "App", to: `/apps/${appId}` });
    if (agentId) crumbs.push({ label: agent.data?.name ?? "Agent" });
    else if (pathname.endsWith("/agents/new")) crumbs.push({ label: "New agent" });
  }
  const last = crumbs.at(-1)!;
  crumbs[crumbs.length - 1] = { label: last.label };
  return crumbs;
}

/** Sticky header with breadcrumbs. `onMenu` is passed only on small screens, where it shows the drawer's menu button. */
export function TopBar({ onMenu, pathname }: { onMenu?: () => void; pathname: string }) {
  const matches = useMatches();
  const crumbs = useCrumbs(pathname, (matches.at(-1)?.params ?? {}) as Record<string, string | undefined>);
  return (
    <AppBar position="sticky" component="header">
      <Toolbar variant="dense" disableGutters sx={{ minHeight: 48, px: { xs: 4, md: 6 }, gap: 2 }}>
        {onMenu && <IconButton aria-label="Open navigation" onClick={onMenu} edge="start" sx={{ width: 32, height: 32 }}><MenuIcon fontSize="small" /></IconButton>}
        <Breadcrumbs aria-label="Breadcrumb" separator="/" sx={{ fontSize: 13, "& .MuiBreadcrumbs-separator": { color: "text.secondary" } }}>
          {crumbs.map((c, i) => c.to && i < crumbs.length - 1
            ? <Link key={c.label} component={RouterLink} to={c.to} color="text.secondary" underline="hover" sx={{ fontWeight: 400 }}>{c.label}</Link>
            : <Typography key={c.label} variant="body2" color="text.primary" aria-current="page" sx={{ fontWeight: 550 }}>{c.label}</Typography>)}
        </Breadcrumbs>
      </Toolbar>
    </AppBar>
  );
}
