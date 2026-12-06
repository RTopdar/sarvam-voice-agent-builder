---
type: Module
title: Web command palette
description: Ctrl/Cmd+K dialog for jumping to pages, apps and agents, creating apps and agents, and toggling the theme.
resource: web/src/components/CommandPalette.tsx
tags: [web, navigation, accessibility]
status: stable
---

# Web command palette

- Opens with Ctrl/Cmd+K (`usePaletteShortcut`, ignored while composing, when already handled or when another dialog is open) or from the sidebar search row.
- Commands: Go to (Apps, Templates, Latency, Prices, every app, agents of the current app), Create (New app opens `/apps?new=1`, New agent when inside an app), Preferences (Toggle theme).
- Case-insensitive substring match over label and keywords (no fuzzy ranking; upgrade past ~50 items).
- ARIA combobox pattern: input `role="combobox"` with `aria-activedescendant`, `role="listbox"` and `role="option"`; arrows move, Enter runs, Esc closes and MUI returns focus to the trigger.
- Apps and agents load only while the palette is open.

Related: [web_app_shell](/doc/feature/web_app_shell.md), [web_apps](/doc/feature/web_apps.md).
