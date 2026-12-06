---
type: Module
title: Web auth, store and app shell
description: React admin UI foundation: Redux store, RTK Query base API with token refresh, login, admin-only route guard, and the MUI layout ([app shell](/doc/feature/web_app_shell.md)) with route table.
resource: web/src/app, web/src/features/auth, web/src/api
tags: [web, auth, store, frontend]
status: stable
---

# Web auth, store and app shell

## Purpose

Shared frontend plumbing for the admin UI under `web/`. Every feature page depends on it.

## Parts

- `app/store.ts`, `app/hooks.ts`: Redux store and typed hooks. `api/baseApi.ts`: RTK Query base with bearer token and refresh.
- `features/auth/`: login page, `authSlice` (token state), `authApi` (login, refresh, logout), `RequireAdmin` guard (superuser only).
- `app/routes.tsx`: route table. `/login` and `/signup` are public (split layout with a decorative brand panel, `features/auth/AuthShell.tsx`); the rest sit under `Layout`. Unknown paths go to `NotFoundPage`.
- `app/theme.ts`, `lib/`: MUI theme ([design system](/doc/feature/web_design_system.md)) and shared helpers (`ConfirmDialog`, `apiError`, `format`, `fields`, `languages`).

## Behaviour (from commit history)

Logout revokes the refresh token server-side and clears the cache. A late 401 and multi-tab refresh are handled. Tests cover forced logout and no-token paths.

Backend counterparts: [service_auth](/doc/feature/service_auth.md), [api_routes_auth](/doc/feature/api_routes_auth.md).
