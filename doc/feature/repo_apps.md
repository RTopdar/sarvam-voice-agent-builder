---
type: Module
title: App repository
description: Pure DB queries for apps (list with inactive filter, get by id or slug).
resource: src/vap/repositories/apps.py
tags: [repository, app, admin]
status: stable
---

# App repository

Pure SQL access for [App](/doc/feature/models_app.md), including active-agent counts and orchestrator owners for list views. No business rules; those live in [service_app](/doc/feature/service_app.md).
