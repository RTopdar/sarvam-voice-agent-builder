---
type: Data Model
title: Conversation, AgentRun and Message models
description: Table definitions for conversations, the agent runs inside them (with optional parent runs), and the messages they contain.
resource: src/vap/models/conversation.py
tags: [models, conversation, agent-run, message, tokens]
status: stable
---

> **Note:** These tables exist in the schema, but no routes or services use them yet.

# Conversation, AgentRun and Message models

## Purpose

Chat history and run accounting. A conversation has messages, and agent runs record each agent's execution inside it.

## Conversation (table `conversation`)

| Field | Type | Constraint |
|---|---|---|
| `user_id` | UUID | FK `user.id`, indexed |
| `entry_agent_id` | UUID | FK `agent.id`; the agent that starts the conversation |
| `channel` | `Channel` | `voice` or `text` |
| `title` | str or None | optional |
| `ended_at` | tz-aware datetime or None | optional |

## AgentRun (table `agent_run`)

| Field | Type | Default / constraint |
|---|---|---|
| `conversation_id` | UUID | FK `conversation.id`, indexed, `ON DELETE CASCADE` |
| `agent_id` | UUID | FK `agent.id` |
| `parent_run_id` | UUID or None | self-FK to `agent_run.id`; set for delegated runs |
| `depth` | int | `0` |
| `status` | `RunStatus` | `running` |
| `langfuse_trace_id` | str or None | external trace reference |
| `input_tokens`, `output_tokens` | int | `0` |
| `latency_ms` | int | `0` |
| `error` | str or None | optional |

## Message (table `message`)

| Field | Type | Default / constraint |
|---|---|---|
| `conversation_id` | UUID | FK `conversation.id`, indexed, `ON DELETE CASCADE` |
| `run_id` | UUID or None | FK `agent_run.id` |
| `role` | `MessageRole` | `user`, `assistant`, `tool`, `system` |
| `content` | str | required |
| `tool_calls` | JSON dict or None | optional |
| `audio_ref` | str or None | optional reference to audio |

## Gotchas

- Deleting a conversation cascades to its runs and messages. Deleting an `agent_run` does not cascade to its messages (the `message.run_id` FK has no `ondelete`).
- `depth` and `parent_run_id` describe delegation nesting. Nothing here enforces the agent's `max_delegation_depth`.
- Token counts and latency default to `0`; they are not computed in this file.

## Related

- [Agent models](/doc/feature/models_agent.md)
- [Citation model](/doc/feature/models_citation.md)
- [Base model and enums](/doc/feature/models_base_enums.md)
- [User and auth models](/doc/feature/models_user_auth.md)
