---
type: Module
title: Core logging (structlog setup)
description: Configures structlog and stdlib logging with JSON or console output, ISO UTC timestamps and key-based redaction (src/vap/core/logging.py).
resource: src/vap/core/logging.py
tags: [logging, structlog, redaction, observability]
status: stable
---

# Core logging (structlog setup)

## Purpose
One call, `setup_logging(level, json_logs)`, makes structlog and the stdlib `logging` root logger emit the same format.

## Key behaviour / public API
- `setup_logging(level: str, json_logs: bool) -> None`.
- Processor chain (shared for structlog and foreign stdlib records):
  1. `merge_contextvars` (bound request context such as request id).
  2. `add_log_level`.
  3. `TimeStamper(fmt="iso", utc=True)`.
  4. `_redact`.
- Renderer: `JSONRenderer` when `json_logs` is true, otherwise `ConsoleRenderer`.
- Replaces the root logger's handlers with a single `StreamHandler`, and sets the root level.
- Filtering uses `make_filtering_bound_logger(level)`, so calls below the level are dropped cheaply.
- `_redact` replaces the value with `"***"` for any top-level key whose lowercase name contains one of: `password`, `token`, `secret`, `authorization`, `api_key`, `cookie`.

## Gotchas / decisions
- Uvicorn handlers are cleared, so uvicorn does not double-print. `uvicorn.access` is disabled; request logging is done by the app instead.
- Redaction matches key names only. A sensitive value under an innocent key is not masked, and nested dicts are not walked.
- `cache_logger_on_first_use=True`: configure logging once, before the first logger is used.
- `level` must be a valid level name; `logging.getLevelName` is used to map it.

## Related
- [Config](/doc/feature/core_config.md)
- [Tracing](/doc/feature/core_tracing.md)
- [App main](/doc/feature/app_main.md)
- [Architecture overview](/doc/feature/architecture_overview.md)
