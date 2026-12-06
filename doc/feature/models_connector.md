---
type: Data Model
title: Connector and Tool models
description: Table definitions for external tool connectors and the tools they expose, with per-owner and per-connector uniqueness.
resource: src/vap/models/connector.py
tags: [models, connector, tool, mcp, http, databricks]
status: stable
---

> **Note:** These tables exist in the schema, but no routes or services use them yet.

# Connector and Tool models

## Purpose

Schema for external integrations (`connector`) and the individual tools each one exposes (`tool`).

## Connector (table `connector`)

| Field | Type | Default / constraint |
|---|---|---|
| `owner_id` | UUID | FK `user.id`, indexed |
| `name` | str | required |
| `type` | `ConnectorType` | `http`, `mcp`, or `databricks` |
| `config` | JSON dict | `{}`, not null |
| `encrypted_secrets` | str or None | stored as a string; no encryption logic in this file |
| `status` | `ConnectorStatus` | `active` |
| `last_health_check_at` | tz-aware datetime or None | optional |
| `last_error` | str or None | optional |

## Tool (table `tool`)

| Field | Type | Default / constraint |
|---|---|---|
| `connector_id` | UUID | FK `connector.id`, indexed, `ON DELETE CASCADE` |
| `name` | str | unique per connector |
| `description` | str | required |
| `input_schema` | JSON dict | `{}`, not null |
| `is_retrieval` | bool | `False` |
| `is_enabled` | bool | `True` |

Unique: `(connector_id, name)`.

## Gotchas

- Deleting a connector removes its tools at the database level (`ondelete="CASCADE"` on `tool`).
- `encrypted_secrets` is only a column. The field name says encrypted, but this model does not encrypt or decrypt anything.
- `AgentTool` (in `agent.py`) references `tool.id`, so tools are the join target for agent permissions.

## Related

- [Agent models](/doc/feature/models_agent.md)
- [Base model and enums](/doc/feature/models_base_enums.md)
- [Security](/doc/feature/core_security.md)
