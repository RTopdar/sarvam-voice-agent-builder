---
type: Data Model
title: Conversation, turn (AgentRun) and Message models
description: Table definitions for voice conversations, their per-turn records with measured latency, and stored final messages.
resource: src/vap/models/conversation.py
tags: [models, conversation, turn, message, latency]
status: stable
---

> **Note:** Tables and repositories exist; the voice runtime that writes them ships in later plan 2 tasks.

# Conversation, AgentRun and Message models

## Conversation (table `conversation`)

`user_id` (FK, indexed), `app_id` (FK `app`, indexed), `entry_agent_id` (the orchestrator), `active_agent_id` (changes on handoff), `caller_ref` (user id now, phone number later), `channel` (`voice`), `title`, `ended_at`, `ended_reason`, `duration_ms`, `handoff_count` (default 0).

## AgentRun (table `agent_run`) is the turn

`id` is the turn id. `conversation_id` (cascade), `agent_id`, `index` (unique per conversation), `kind` (`greeting` or `caller`), `interrupted`, `status`, `langfuse_trace_id`, `input_tokens`, `output_tokens`, `latency_ms`, `error`. Measured stages in ms, all nullable: `eos_ms`, `stt_ms`, `llm_ttft_ms`, `tts_ttfb_ms`, `gap_ms`, and `greet_ms` (greeting turn only: session start to first greeting audio byte).

## Message (table `message`)

`conversation_id` (cascade), `run_id` (the turn), `agent_id`, `role` (`user` or `assistant`), `content`, `interrupted`, `language`, `tool_calls` (JSON), and `input_tokens`, `output_tokens`, `reasoning_tokens` (nullable). Only final text is stored. There is no audio column: caller audio is never persisted.

## Gotchas

- Removed: `agent_run.parent_run_id`, `agent_run.depth`, `message.audio_ref`.
- Deleting a conversation cascades to runs and messages, but `handoff_event`, `usage_event` and `tool_call` reference `agent_run` without cascade.

## Related

- [Ledger models](/doc/feature/models_ledger.md)
- [Conversation repository](/doc/feature/repo_conversations.md)
- [Agent models](/doc/feature/models_agent.md)
- [Base model and enums](/doc/feature/models_base_enums.md)
