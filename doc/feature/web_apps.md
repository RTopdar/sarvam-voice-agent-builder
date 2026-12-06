---
type: Module
title: Web apps feature
description: Admin pages to list, create, and edit apps (name, slug, default language, general instruction) and see their agents.
resource: web/src/features/apps
tags: [web, app, admin]
status: stable
---

# Web apps feature

- `AppsPage`: list and create apps. `AppDetailPage`: edit an app and list its agents.
- `appsApi.ts` (RTK Query endpoints), `appSchema.ts` (client validation mirroring [schemas_app](/doc/feature/schemas_app.md)).
- `LanguageSelect`: picker over the supported codes ([core_sarvam_langs](/doc/feature/core_sarvam_langs.md)).

Backend: [api_routes_admin](/doc/feature/api_routes_admin.md).

## UI (redesign)

Apps list is a `DataTable` (name plus mono slug, tabular agent count, status chip) with skeleton rows and a first-use `EmptyState`; `?new=1` opens the create dialog. App detail shows an agents table (orchestrator first) above a Settings card.
