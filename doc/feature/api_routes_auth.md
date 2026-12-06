---
type: API
title: Auth routes
description: Endpoints for register, login, token refresh and logout under /api/v1/auth, with their status codes.
resource: src/vap/api/v1/auth.py
tags: [api, auth, jwt, routes]
status: stable
---

# Auth routes (`/api/v1/auth`)

## Purpose
Account registration and token lifecycle. Logic lives in `auth_service`; these routes map service results and errors to HTTP.

## Key behaviour / public API

| Method | Path | Body / form | Success | Errors |
|--------|------|-------------|---------|--------|
| POST | `/api/v1/auth/register` | `UserCreate` JSON | 201, `UserRead` | 403 `Registration is disabled` (`allow_registration` false), 409 `Email already registered` (on `EmailTaken`), 429 (rate limit) |
| POST | `/api/v1/auth/login` | OAuth2 password form (`username`, `password`) | 200, `TokenPair` | 401 with `WWW-Authenticate: Bearer` (on `AuthError`, message is the error text), 429 (rate limit) |
| POST | `/api/v1/auth/refresh` | `RefreshRequest` JSON (`refresh_token`) | 200, `TokenPair` | 401 with `WWW-Authenticate: Bearer` (on `AuthError`) |
| POST | `/api/v1/auth/logout` | `RefreshRequest` JSON | 204, no body | No `AuthError` mapping in this route; any error raised by `auth_service.logout` propagates |

Notes:
- `login` takes the OAuth2 form via `OAuth2PasswordRequestForm`, so the username field is the login identifier as the service defines it.
- Routes use `SessionDep` and `SettingsDep` from [deps](/doc/feature/api_deps.md). The service receives the session and settings; the route does not commit.

## Gotchas / decisions
- Only `AuthError` is translated to 401. `EmailTaken` is translated to 409 only on register.
- The `WWW-Authenticate: Bearer` header is set on 401 responses from login and refresh.
- Logout returns 204 whatever the service does with the token, unless it raises.

## Related
- [Users routes](/doc/feature/api_routes_users.md)
- [Auth service](/doc/feature/service_auth.md)
- [User schemas](/doc/feature/schemas_user.md)
- [Security](/doc/feature/core_security.md)
- [API dependencies](/doc/feature/api_deps.md)
