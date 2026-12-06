---
type: Module
title: Web app shell (sidebar, top bar, theme toggle)
description: Layout with a collapsible sidebar, breadcrumb top bar, mobile drawer, skip link and a light/dark/system toggle.
resource: web/src/app/Layout.tsx, web/src/app/Sidebar.tsx, web/src/app/TopBar.tsx, web/src/app/ThemeToggle.tsx
tags: [web, layout, navigation]
status: stable
---

# Web app shell

- `Sidebar`: 240px, 56px collapsed (icon rail with tooltips). Collapse state persists in `localStorage["vap.sidebar"]`. Nav is `nav[aria-label="Main"]` in two groups (Build: Apps, Templates; Monitor: Latency, Prices); the active `NavLink` has `aria-current="page"`. Bottom row: user menu (email, Log out dispatches `logout`), `ThemeToggle`, collapse button.
- Below 900px the sidebar becomes a temporary `Drawer` opened from the top bar.
- `TopBar`: sticky 48px header with `nav[aria-label="Breadcrumb"]` (Apps / app name / agent name), built from route params and cached RTK queries.
- `ThemeToggle`: cycles system, light, dark through MUI `useColorScheme`; MUI persists the mode in `localStorage["mui-mode"]`; system mode follows `prefers-color-scheme`.
- `Layout`: skip link first in the DOM, `main#main-content` with max width 1200, hosts the [command palette](/doc/feature/web_command_palette.md).

Related: [web_auth_store](/doc/feature/web_auth_store.md), [web_design_system](/doc/feature/web_design_system.md).
