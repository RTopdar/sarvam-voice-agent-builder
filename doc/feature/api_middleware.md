---
type: Module
title: Request context middleware
description: Per-request request_id, structlog context, optional Langfuse span with untraced paths, and x-request-id response header.
resource: src/vap/api/middleware.py
tags: [api, middleware, logging, tracing, langfuse, request-id]
status: stable
---

# Request context middleware (`middleware.py`)

## Purpose
`RequestContextMiddleware` (a Starlette `BaseHTTPMiddleware`) wraps every HTTP request with a request ID, log context, a timing log line, and an optional Langfuse trace span.

## Key behaviour / public API

Per request, in order:
1. `request_id` = incoming `x-request-id` header, or a new `uuid4().hex` if absent. The incoming value is used as-is (no validation or length check).
2. `structlog.contextvars.clear_contextvars()`, then bind `request_id`, `method`, `path`.
3. If `app.state.langfuse` is set and the path is not untraced, open a span named `"{METHOD} {path}"` (`as_type="span"`). Bind `langfuse_trace_id` to structlog. After the response, update the span metadata with `status_code` and `request_id`.
4. Call the downstream app.
5. Set response header `x-request-id` to the request ID.
6. Log `http.request` with `status` and `duration_ms` (rounded to 0.1 ms).

Untraced paths (`_UNTRACED`): `/health`, `/docs`, `/openapi.json`, `/redoc`. These still get request ID, logging and the header; they only skip the Langfuse span.

When Langfuse is not configured (`app.state.langfuse` is `None`), no spans are created but everything else still runs.

## Gotchas / decisions
- Context vars are cleared at the start of each request, so context from a previous request does not leak. `user_id` is added later by [deps](/doc/feature/api_deps.md).
- Because the header value is trusted, a client can set its own request ID (it is echoed back and written to logs). There is no length or character check.
- The timing log is emitted after the response is produced, so it measures the full handler time, not just the body stream.
- Registered in [app factory](/doc/feature/app_main.md) via `app.add_middleware`.

## Related
- [API dependencies](/doc/feature/api_deps.md)
- [Logging](/doc/feature/core_logging.md)
- [Tracing](/doc/feature/core_tracing.md)
- [App factory](/doc/feature/app_main.md)
- [Architecture overview](/doc/feature/architecture_overview.md)
