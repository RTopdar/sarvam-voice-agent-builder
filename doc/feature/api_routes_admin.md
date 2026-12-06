---
type: Module
title: Admin API routes
description: Superuser-only REST routes under /api/v1/admin for templates, apps, agents, prompt preview, prices, models and latency.
resource: src/vap/api/v1/admin.py
tags: [api, admin, routes]
status: stable
---

# Admin API routes

Mounted at `/api/v1/admin` with `require_superuser` on the parent router (`admin.py`). Admins see all apps and agents (AGENTS.md rule 5).

| Prefix | Routes | Module / concept |
|---|---|---|
| `/templates` | list, create, get, patch, delete | `admin_templates.py` / [service_template](/doc/feature/service_template.md) |
| `/apps` | list, create, get, patch, delete (soft) | `admin_apps.py` / [service_app](/doc/feature/service_app.md) |
| `/apps/{id}/agents`, `/agents/{id}` | list, create, orchestrator switch, get, patch, delete (soft) | `admin_agents.py` / [service_agent](/doc/feature/service_agent.md) |
| `/prompt-preview` | POST | `admin_prompt.py` / [service_prompt](/doc/feature/service_prompt.md) |
| `/prices` | list, create, patch | `admin_prices.py` / [service_price](/doc/feature/service_price.md) |
| `/models` | list | `admin_models.py` / [service_model_catalog](/doc/feature/service_model_catalog.md) |
| `/latency` | POST probe, GET stats, GET series | `admin_latency.py` / [service_latency](/doc/feature/service_latency.md), [service_latency_probe](/doc/feature/service_latency_probe.md) |

Payloads use `StrictModel` schemas ([schemas_agent](/doc/feature/schemas_agent.md), [schemas_app](/doc/feature/schemas_app.md), [schemas_template](/doc/feature/schemas_template.md), [schemas_price](/doc/feature/schemas_price.md), [schemas_prompt](/doc/feature/schemas_prompt.md), [schemas_latency](/doc/feature/schemas_latency.md), [schemas_models_catalog](/doc/feature/schemas_models_catalog.md)).
