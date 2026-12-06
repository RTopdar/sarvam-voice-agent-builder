---
type: Module
title: Auth rate limit
description: In-memory per-IP sliding-window limiter on /auth/login and /auth/register, plus the registration gate setting.
resource: src/vap/api/rate_limit.py
tags: [api, security, rate-limit, auth]
status: stable
---

# Auth rate limit (`rate_limit.py`)

## Purpose
Slow down password guessing and sign-up abuse on the two public credential endpoints.

## Key behaviour / public API
- `limit_auth` is a FastAPI dependency on `POST /auth/login` and `POST /auth/register`. It keeps a deque of hit times per `path|client IP`; more than 10 hits in 60 seconds raises 429 with `Retry-After: 60`.
- Skipped when `Settings.rate_limit_enabled` is false (`RATE_LIMIT_ENABLED=false`). The test suite turns it off in `tests/conftest.py`; tests that exercise it replace `app.state.settings`. `reset()` clears the counters between tests.
- Registration itself is gated separately by `allow_registration` ([core_config](/doc/feature/core_config.md)): 403 when off.

## Gotchas / decisions
- `shortcut:` state lives in process memory. With N workers the effective limit is N x 10, a restart clears it, and behind a reverse proxy every request shares the proxy's IP. Move to a shared store and a trusted `X-Forwarded-For` before running more than one process. Behind a reverse proxy start uvicorn with `--proxy-headers --forwarded-allow-ips=<proxy ip>` so `request.client.host` is the real client.
- Idle keys are swept once more than 1000 are tracked, so the dict cannot grow without bound.
- The probe endpoint is not covered.

## Related
- [Auth routes](/doc/feature/api_routes_auth.md)
- [Config](/doc/feature/core_config.md)
