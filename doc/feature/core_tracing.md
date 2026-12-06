---
type: Module
title: Core tracing (Langfuse init and shutdown)
description: Creates an optional Langfuse client at startup when keys are configured, and flushes it on shutdown (src/vap/core/tracing.py).
resource: src/vap/core/tracing.py
tags: [tracing, langfuse, observability, startup]
status: stable
---

# Core tracing (Langfuse init and shutdown)

## Purpose
Provides an optional Langfuse client for request tracing. Tracing is off unless Langfuse keys are set.

## Key behaviour / public API
- `async init_tracing(settings) -> Langfuse | None`:
  - Returns `None` and logs `tracing.disabled` when `settings.langfuse_enabled` is false.
  - Otherwise builds `Langfuse(public_key, secret_key, host=langfuse_host, environment=env)`.
  - Runs `client.auth_check` in a thread (`asyncio.to_thread`).
  - On exception, logs `tracing.auth_check_failed` with the exception type only, and still returns the client.
  - On success logs `tracing.ready`; if the check returns false, logs `tracing.auth_rejected`. The client is returned in both cases.
- `async shutdown_tracing(client)`: if the client is not `None`, calls `client.shutdown` in a thread, which flushes pending events.

## Gotchas / decisions
- Startup never fails because of Langfuse. Network or auth errors only produce a log line.
- A rejected auth check does not return `None`, so the app still holds a client that may fail to send. Callers should not assume a non-None client means tracing works.
- Only the exception class name is logged, because `str(exc)` can dump response headers.
- The `None` check on keys in `init_tracing` exists for type narrowing; `langfuse_enabled` already guarantees both keys.

## Related
- [Config](/doc/feature/core_config.md)
- [Logging](/doc/feature/core_logging.md)
- [App main](/doc/feature/app_main.md)
- [Docker and environment](/doc/feature/infra_docker_env.md)
