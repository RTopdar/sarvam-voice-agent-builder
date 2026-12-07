---
type: Module
title: Core retry (db_retry)
description: tenacity policy for transient DB errors. Re-runs a whole-transaction function after a rollback; never used on repositories or mid-transaction helpers.
resource: src/vap/core/retry.py
tags: [database, retry, transaction, resilience]
status: stable
---

# Core retry (db_retry)

`db_retry` retries a call up to `DB_ATTEMPTS` (3) times on transient errors (`core.errors.is_transient`), with random exponential backoff up to 4 s. Before each retry it rolls back the `AsyncSession` passed as the first argument, then re-raises the last error.

## Where it applies

Only functions that own the whole transaction and take the `AsyncSession` first: service reads and idempotent writes (for example in `app_service`, `agent_service`, `price_service`, `latency_service`, `conversation_service`, `template_service`), and the access-token lookup in `api/deps.py`.

## Gotchas / decisions

- Never on repositories or helpers called inside a larger transaction. The rollback drops rows flushed earlier in that transaction and releases its locks ([INC-001](/doc/bug/incidents/INC-001-db-retry-rolled-back-flushed-rows.md)).
- The voice runtime uses the same policy in `runtime/turn_store.py`: the pre-turn reads and the turn save are each one `db_retry` unit.

## Related

- [DB engine](/doc/feature/db_engine.md)
- [Repo conversations](/doc/feature/repo_conversations.md)
