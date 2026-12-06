---
type: Module
title: Core security (passwords and JWT)
description: Password hashing with pwdlib, SHA-256 token hashing, and HS256 JWT encode/decode with access and refresh token types (src/vap/core/security.py).
resource: src/vap/core/security.py
tags: [security, jwt, password, hashing, auth]
status: stable
---

# Core security (passwords and JWT)

## Purpose
Low-level primitives used by the auth service: hash and verify passwords, hash opaque tokens, and issue and validate signed JWTs.

## Key behaviour / public API
- `hash_password(password) -> str` and `verify_password(password, hashed) -> bool`, using `PasswordHash.recommended()` (pwdlib).
- `hash_token(token) -> str`: hex SHA-256 of the token. Used to store refresh tokens without keeping them in plain text.
- `encode_token(settings, *, user_id, jti, kind) -> (token, expires)`:
  - `kind` is `"access"` (TTL = `access_token_ttl_min` minutes) or `"refresh"` (TTL = `refresh_token_ttl_days` days).
  - Claims: `sub`, `jti`, `type`, `iat`, `exp`, validated by `TokenClaims`.
  - Algorithm HS256, signed with `jwt_secret`.
- `decode_token(settings, token, expected) -> TokenClaims`:
  - Requires `exp`, `iat`, `sub`, `jti`.
  - Raises `jwt.PyJWTError` or `pydantic.ValidationError` on any invalid token. Raises `jwt.InvalidTokenError` if `type` does not match `expected`.
- `DUMMY_HASH`: a precomputed hash of a fake password, for timing-safe login when the email is unknown.

## Gotchas / decisions
- The `type` claim stops an access token being used as a refresh token, and the reverse.
- `TokenClaims` is `extra="forbid"` and frozen, so unexpected claims are rejected.
- `hash_token` is unsalted SHA-256. That is fine for high-entropy random tokens, not for passwords.
- `DUMMY_HASH` is computed at import time, so importing this module costs one password hash.

## Related
- [Config](/doc/feature/core_config.md)
- [Service: auth](/doc/feature/service_auth.md)
- [Models: user auth](/doc/feature/models_user_auth.md)
- [API routes: auth](/doc/feature/api_routes_auth.md)
- [API deps](/doc/feature/api_deps.md)
