---
type: Data Model
title: Agent, AgentLink and AgentTool models
description: Table definitions for agents, directed agent-to-agent links, and agent-to-tool assignments, with their uniqueness and check constraints.
resource: src/vap/models/agent.py
tags: [models, agent, delegation, tools, constraints]
status: stable
---

> **Note:** These tables exist in the schema, but no routes or services use them yet.

# Agent, AgentLink and AgentTool models

## Purpose

Schema for configurable agents, the delegation or handoff graph between them, and which tools each agent may call.

## Agent (table `agent`)

| Field | Type | Default / constraint |
|---|---|---|
| `owner_id` | UUID | FK `user.id`, indexed |
| `name`, `slug`, `description`, `system_prompt` | str | required |
| `model_provider`, `model_name` | str | required |
| `model_params` | JSON dict | `{}`, not null |
| `citation_mode` | `CitationMode` | `required` |
| `max_delegation_depth` | int | `3` |
| `voice_config` | JSON dict or None | optional |
| `is_active` | bool | `True` |
| `version` | int | `1` |

Unique: `(owner_id, slug)`. A slug is unique per owner, not globally.

## AgentLink (table `agent_link`)

| Field | Type | Default / constraint |
|---|---|---|
| `source_agent_id`, `target_agent_id` | UUID | FK `agent.id`, both indexed |
| `link_type` | `LinkType` | `delegate` |
| `tool_name_override` | str or None | optional |
| `instructions` | str or None | optional |
| `is_active` | bool | `True` |

Constraints: unique `(source_agent_id, target_agent_id)`; check `source_agent_id <> target_agent_id` (no self-links).

## AgentTool (table `agent_tool`)

| Field | Type | Constraint |
|---|---|---|
| `agent_id` | UUID | PK part, FK `agent.id` |
| `tool_id` | UUID | PK part, FK `tool.id` |
| `config_override` | JSON dict or None | optional |

Composite primary key `(agent_id, tool_id)`. Inherits no id or timestamps.

## Gotchas

- `AgentTool` FKs have no `ondelete` clause, so deleting an agent or tool that is still referenced will fail at the database.
- `max_delegation_depth` is stored only. Nothing in this code enforces it yet.

## Related

- [Base model and enums](/doc/feature/models_base_enums.md)
- [Connector models](/doc/feature/models_connector.md) (defines `tool`)
- [Conversation models](/doc/feature/models_conversation.md)
- [User and auth models](/doc/feature/models_user_auth.md)
