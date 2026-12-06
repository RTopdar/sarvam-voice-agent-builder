---
type: Data Model
title: HandoffEvent, UsageEvent and ToolCall models
description: Per-conversation handoff records, the billable usage ledger with pinned prices, and idempotent tool-call records.
resource: src/vap/models/ledger.py
tags: [models, ledger, usage, cost, handoff, tool-call]
status: stable
---

# Ledger models

## HandoffEvent (`handoff_event`)

`conversation_id` (cascade), `run_id`, `from_agent_id`, `to_agent_id`, `issue_summary`, `announcement`, `confirmed` (nullable).

## UsageEvent (`usage_event`)

One billable provider call. `stage` is `stt`, `llm` or `tts` (enforced by the ledger service; the column shares the `latency_stage` Postgres type). Units: `input_tokens`, `cached_tokens`, `output_tokens`, `reasoning_tokens` (a subset of output), `audio_ms`, `chars`. Also `latency_ms`, `ttft_ms`, `price_ids` (JSON list of the `price` row ids used), `cost_inr` (`Numeric(18,8)`, `None` when unpriced), `estimated`, `request_id`, `langfuse_trace_id`.

## ToolCall (`tool_call`)

`conversation_id`, `run_id`, `agent_id`, `tool`, `args_hash`, `idempotency_key` (unique together with `conversation_id`), `status`, `result` (JSON), `duration_ms`, `cached_hit`.

## Gotchas

- STT cost is estimated: Sarvam bills the audio sent, including VAD hangover (D-STT-4), so `estimated` is true for STT rows.
- `cost_inr = None` means unknown price, never zero.

## Related

- [Ledger service](/doc/feature/service_ledger.md)
- [Conversation models](/doc/feature/models_conversation.md)
- [Price model](/doc/feature/models_price.md)
