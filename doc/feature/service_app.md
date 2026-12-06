---
type: Service
title: App service
description: App CRUD and deactivation, returning read models with the orchestrator resolved.
resource: src/vap/services/app_service.py
tags: [service, app, admin]
status: stable
---

# App service

## Purpose

Admin app management behind [admin API](/doc/feature/api_routes_admin.md). Storage is [repo_apps](/doc/feature/repo_apps.md).

## Behaviour

- `create_app` / `update_app` raise `AppSlugTaken`; missing apps raise `AppNotFound`.
- `deactivate_app` is a soft delete (`is_active = false`).
- List/get return `AppRead` read models.

Model: [models_app](/doc/feature/models_app.md).
