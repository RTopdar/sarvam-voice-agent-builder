---
type: Incident
title: DB retry rolled back flushed rows mid-transaction
description: The per-statement db_retry on repository reads rolled back the session, dropping rows flushed earlier in the same transaction and their row locks.
status: resolved
resource: src/vap/core/retry.py
tags: [database, retry, transaction, sqlalchemy]
---

# INC-001: DB retry rolled back flushed rows mid-transaction

Affects: [db_engine](/doc/feature/db_engine.md), [service_agent](/doc/feature/service_agent.md)

## Root cause

`db_retry` rolls the session back before each retry. It was also applied to repository functions (`list_agents`, `get_by_slug`, `list_apps`, `count_active_agents`, `orchestrator_owners`, latency and price reads, user lookups). When one of those ran inside a larger transaction, a transient error triggered a rollback that discarded rows flushed earlier in that transaction and released its row locks.

## Resolution method

Commit `cc28939`. The retry is now allowed only where a function owns the whole transaction and takes the `AsyncSession` first (service reads, idempotent updates, the access-token lookup in `deps.py`). Repository functions no longer carry `@db_retry`. The policy is documented in `core/retry.py` and `IMPLEMENTATION_PLAN.md`. `tests/test_db_retry.py` covers the change. `AppNotFound` and `TemplateNotFound` were also defined once and reused.

## Final status

Resolved. Transient retries now run only on whole-transaction owners.
