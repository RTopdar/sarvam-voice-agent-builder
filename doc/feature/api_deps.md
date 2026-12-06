---
type: Module
title: API dependencies (deps)
description: FastAPI dependency providers for settings, DB session, bearer-token current user and superuser gating.
resource: src/vap/api/deps.py
tags: [api, fastapi, dependencies, auth, settings, session]
status: stable
---

# API dependencies (`deps.py`)

## Purpose
Shared FastAPI dependencies used by every route. They pull the `Settings` object and a DB session from `app.state` (set in the app lifespan) and resolve the caller from a Bearer token.

## Key behaviour / public API

| Name | Kind | What it does |
|------|------|--------------|
| `get_settings(request)` | dependency | Returns `request.app.state.settings`. |
| `get_session(request)` | dependency (generator) | Opens one `AsyncSession` from `app.state.session_factory` per request. Does not commit. |
| `SettingsDep`, `SessionDep` | `Annotated` aliases | Shorthand for the two above. |
| `oauth2` | `OAuth2PasswordBearer` | `tokenUrl="/api/v1/auth/login"`. |
| `get_current_user(token, settings, session)` | dependency | Decodes an `access` token via `security.decode_token`, loads the user by `claims.sub`, returns it. |
| `CurrentUser` | `Annotated` alias | `Depends(get_current_user)`. |
| `require_superuser(user)` | dependency | Returns the user if `is_superuser`, else 403. |

Failure modes of `get_current_user`:
- Bad or expired token (`jwt.PyJWTError`) or payload `ValidationError`: 401 `Invalid credentials` with `WWW-Authenticate: Bearer`.
- User missing or `is_active` false: same 401.
- `require_superuser` raises 403 `Superuser only`.

## Gotchas / decisions
- Logging context: on success, `get_current_user` binds `user_id` into structlog contextvars, so every later log line in the request carries it. Anonymous requests never get this binding.
- Inactive users are rejected on every request, so soft-deleting a user (see [API users routes](/doc/feature/api_routes_users.md)) takes effect without token revocation.
- The session dependency only opens and closes the session. Commits are done by the caller (services/routes).
- `require_superuser` depends on `CurrentUser`, so an unauthenticated call gets 401 before any 403 check.

## Related
- [API middleware](/doc/feature/api_middleware.md)
- [App factory](/doc/feature/app_main.md)
- [Security](/doc/feature/core_security.md)
- [Config](/doc/feature/core_config.md)
- [User repository](/doc/feature/repo_users.md)
- [User model](/doc/feature/models_user_auth.md)
- [Architecture overview](/doc/feature/architecture_overview.md)
