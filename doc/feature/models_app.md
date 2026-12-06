---
type: Data Model
title: App model
description: Table for an app, the deployable voice product that owns agents and points at one orchestrator agent.
resource: src/vap/models/app.py
tags: [models, app, admin]
status: stable
---

# App model (table `app`)

## Purpose

One **App** is what an end user talks to. It owns its agents (see [models_agent](/doc/feature/models_agent.md)) and names one orchestrator.

## Fields

- `name`, `slug` (unique, indexed), `general_instruction`, `default_language` (default `en-IN`), `history_window` (default 20), `is_active`.
- `orchestrator_agent_id`: nullable UUID, **no foreign key** to avoid an app/agent cycle. Validated in the service layer ([service_agent](/doc/feature/service_agent.md)).

Managed through [service_app](/doc/feature/service_app.md) and the [admin API](/doc/feature/api_routes_admin.md).
