---
type: Data Model
title: Citation model
description: Table for source citations attached to a message, with the source_metadata column renamed from metadata.
resource: src/vap/models/citation.py
tags: [models, citation, message, tool]
status: stable
---

> **Note:** This table exists in the schema, but no routes or services use it yet.

# Citation model

## Purpose

Records the sources an assistant message cites, such as a retrieved document or a tool result.

## Citation (table `citation`)

| Field | Type | Default / constraint |
|---|---|---|
| `message_id` | UUID | FK `message.id`, indexed, `ON DELETE CASCADE` |
| `source_id` | str | required; identifier of the source |
| `tool_id` | UUID or None | FK `tool.id`; which tool produced the source |
| `uri` | str | required |
| `title` | str or None | optional |
| `snippet` | str | required |
| `source_metadata` | JSON dict | `{}`, not null |

Inherits `id`, `created_at`, `updated_at` from `IdTimestamps`.

## Gotchas and decisions

- The column is named `source_metadata` in code, not `metadata`. The comment in the file says `metadata` is reserved on SQLAlchemy declarative classes, so the attribute cannot use that name.
- Deleting a message removes its citations at the database level.
- `tool_id` has no `ondelete`, so deleting a tool that is cited will fail.

## Related

- [Conversation models](/doc/feature/models_conversation.md)
- [Connector models](/doc/feature/models_connector.md) (defines `tool`)
- [Base model and enums](/doc/feature/models_base_enums.md)
