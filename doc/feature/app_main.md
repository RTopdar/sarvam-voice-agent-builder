---
type: Module
title: App factory (main)
description: create_app factory that wires logging, lifespan resources (engine, session factory, tracing), middleware, routers and /health.
resource: src/vap/main.py
tags: [app, fastapi, factory, lifespan, health, startup]
status: stable
---

# App factory (`main.py`)

## Purpose
Builds the FastAPI application. Run it with:

```
uvicorn vap.main:create_app --factory
```

## Key behaviour / public API

`create_app(settings: Settings | None = None) -> FastAPI`
1. Uses the given settings or `get_settings()`.
2. Calls `setup_logging(settings.log_level, json_logs=settings.env == "prod")`. This runs at factory call time, before startup.
3. Defines a `lifespan` that:
   - Startup: creates the engine (`make_engine(settings.database_url)`), stores `settings`, `engine`, `session_factory` and `langfuse` (from `init_tracing(settings)`) on `app.state`, and logs `app.started`.
   - Shutdown: `shutdown_tracing(app.state.langfuse)`, `engine.dispose()`, logs `app.stopped`.
4. Creates `FastAPI(title="Voice Agent Platform", lifespan=lifespan)`. When `settings.env == "prod"`, `docs_url`, `redoc_url` and `openapi_url` are `None`, so no interactive docs or schema are served.
5. Adds `RequestContextMiddleware` (see [middleware](/doc/feature/api_middleware.md)).
6. Includes `api_router` (`/api/v1`, see [user routes](/doc/feature/api_routes_users.md) for the router contents).
7. Registers `GET /health`.

### `GET /health`
- Tag `meta`. Depends on `SessionDep`.
- Runs `SELECT 1` on the database.
- Returns `{"status": "ok", "tracing": "on" | "off"}`, where `tracing` reflects whether `app.state.langfuse` is set.
- If the query fails, the exception is not caught in the handler, so the request returns a server error.

## Gotchas / decisions
- `log_level` and JSON output are chosen from `settings.env`: JSON logs only when `env == "prod"`.
- Settings are read into `app.state` only inside lifespan. Dependencies read them from `app.state`, so they are unavailable if the app is not started (for example when a test skips lifespan).
- Each `create_app()` call builds a new app and new logging setup. The module has no global app instance.

## Related
- [API dependencies](/doc/feature/api_deps.md)
- [API middleware](/doc/feature/api_middleware.md)
- [Config](/doc/feature/core_config.md)
- [Logging](/doc/feature/core_logging.md)
- [Tracing](/doc/feature/core_tracing.md)
- [DB engine](/doc/feature/db_engine.md)
- [Architecture overview](/doc/feature/architecture_overview.md)
