---
type: Data Model
title: Agent and AgentTool models
description: Table definitions for agents (belonging to one app, one active orchestrator max) and agent-to-tool assignments. AgentLink was removed.
resource: src/vap/models/agent.py
tags: [models, agent, handoff, constraints]
status: stable
---

# Agent and AgentTool models

## Agent (table `agent`)

Belongs to exactly one app (`app_id`, indexed). Unique `(app_id, slug)`.

| Field | Notes |
|---|---|
| `name`, `slug`, `description`, `instructions` | `description` is what the orchestrator routes on |
| `tone` | personality text, default `""` |
| `languages` | JSON list, default `["en-IN"]` |
| `voice` | JSON, default `bulbul:v4-flash` + `simran_en_customer`; validated by [schemas_sarvam_config](/doc/feature/schemas_sarvam_config.md) |
| `model_name` | default `sarvam-105b-conversations` (see [core_constants](/doc/feature/core_constants.md)) |
| `model_params` | JSON, validated against Sarvam kwargs |
| `is_orchestrator`, `is_active` | partial unique index: one active orchestrator per app |
| `source_template_id` | nullable FK to `prompt_template`, `ON DELETE SET NULL` |
| `version` | bumped on edit |

## AgentTool (table `agent_tool`)

Composite PK `(agent_id, tool_id)`, optional `config_override`. `tool_id` FKs the unused `tool` table ([models_connector](/doc/feature/models_connector.md)). Not used by any route yet.

## Removed

`AgentLink` (`agent_link`) is gone. Handoff is hub-and-spoke and derived from `is_orchestrator`, so no link table or cycle check exists. The older `owner_id`/`system_prompt` fields described previously are also gone: admins see all agents.

Services: [service_agent](/doc/feature/service_agent.md). Migrations: [migrations_alembic](/doc/feature/migrations_alembic.md).
