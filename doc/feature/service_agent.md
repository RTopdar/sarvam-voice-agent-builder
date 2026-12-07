---
type: Service
title: Agent service
description: Agent CRUD, orchestrator switching and model parameter validation, with template snapshotting and versioning.
resource: src/vap/services/agent_service.py
tags: [service, agent, handoff, admin]
status: stable
---

# Agent service

## Purpose

Business rules for agents behind the [agent routes](/doc/feature/api_routes_admin.md). Storage is [repo_agents](/doc/feature/repo_agents.md).

## Rules

- On create, a `template_id` copies the template text (`_template_body`); `TemplateKindMismatch` if the kind does not fit. The agent keeps no live link to later template edits.
- `version` increments on every update.
- Slug clash raises `AgentSlugTaken`; unknown app/agent/template raise `AppNotFound` (from [service_app](/doc/feature/service_app.md)), `AgentNotFound`, `TemplateNotFound` (from [service_template](/doc/feature/service_template.md)).
- `switch_orchestrator` flushes the old flag before setting the new one, so the partial unique index is never violated. Invalid target raises `InvalidOrchestratorTarget`.
- Deactivate is soft (`is_active = false`). The current orchestrator cannot be deactivated (`OrchestratorConflict`); switch first.
- Create refuses a second orchestrator in the same app (`OrchestratorConflict`).
- Model params are checked against the catalog (`_check_reasoning_effort`); unlisted or provisioned models are allowed. Violations raise `InvalidModelParams`.

Models: [models_agent](/doc/feature/models_agent.md). Schemas: [schemas_agent](/doc/feature/schemas_agent.md).
