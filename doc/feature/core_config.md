---
type: Module
title: Core config (Settings)
description: Typed, env-driven application settings (src/vap/core/config.py) loaded once via get_settings().
resource: src/vap/core/config.py
tags: [config, settings, env, pydantic]
status: stable
---

# Core config (Settings)

## Purpose
Single source of runtime configuration. A pydantic-settings `Settings` class reads environment variables and a `.env` file in the current working directory.

## Key behaviour / public API
- `Settings(BaseSettings)` with `model_config` `env_file=".env"`, `extra="forbid"`, `frozen=True`.
- Fields:
  - `env`: `"dev"` | `"prod"` (default `dev`).
  - `log_level`: `DEBUG|INFO|WARNING|ERROR` (default `INFO`).
  - `database_url`: required, no default.
  - `jwt_secret`: `SecretStr`, min length 32, required. A validator rejects any value containing `change-me` (the old `.env.example` placeholder); `.env.example` now leaves it blank.
  - `allow_registration` (env `ALLOW_REGISTRATION`): default true when `env=dev`, false when `env=prod`, set by a before-validator unless given explicitly. `/auth/register` returns 403 when false.
  - `rate_limit_enabled` (env `RATE_LIMIT_ENABLED`, default true): per-IP limit on `/auth/login` and `/auth/register`, see [api_rate_limit](/doc/feature/api_rate_limit.md). Tests set it false.
  - `access_token_ttl_min` (default 15, must be > 0), `refresh_token_ttl_days` (default 7, must be > 0).
  - `voice_max_call_s` (900), `voice_idle_timeout_s` (60), `barge_in_min_speech_ms` (300): call limits and barge-in threshold, see [runtime_call_session](/doc/feature/runtime_call_session.md).
  - `voice_providers` (`sarvam` | `stub`), `voice_max_concurrent_calls` (5), `voice_max_calls_per_user` (2): see [api_ws_conversations](/doc/feature/api_ws_conversations.md).
  - `langfuse_host` (default `http://localhost:3000`), `langfuse_public_key` / `langfuse_secret_key` (`SecretStr | None`, default `None`).
- Property `langfuse_enabled`: True only when both Langfuse keys are non-empty.
- `get_settings()` is `@lru_cache`d, so every caller shares one instance.

## Gotchas / decisions
- Settings are cached: changing env vars after the first call has no effect in the same process. Tests rely on setting env vars before importing/calling this.
- `extra="forbid"` makes unknown keys in the env file a validation error, so typos fail at startup.
- Secrets are `SecretStr`, so they do not print in reprs; read them with `get_secret_value()`.
- Empty Langfuse keys (`LANGFUSE_PUBLIC_KEY=`) count as disabled, not as set.

## Related
- [Logging](/doc/feature/core_logging.md)
- [Security](/doc/feature/core_security.md)
- [Tracing](/doc/feature/core_tracing.md)
- [Docker and environment](/doc/feature/infra_docker_env.md)
- [Architecture overview](/doc/feature/architecture_overview.md)
