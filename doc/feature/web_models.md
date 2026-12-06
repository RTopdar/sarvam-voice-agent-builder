---
type: Module
title: Web models feature
description: Model picker that lists Sarvam chat models from the catalog with context length, reasoning options and price status.
resource: web/src/features/models
tags: [web, models, admin]
status: stable
---

# Web models feature

- `ModelPicker` renders options from `modelsApi.ts`, which reads [admin_models](/doc/feature/api_routes_admin.md) (backed by [service_model_catalog](/doc/feature/service_model_catalog.md)).
- Shows reasoning efforts and warnings; the agent editor uses it in its model section ([web_agents](/doc/feature/web_agents.md)).
