---
type: Module
title: User and token schemas
description: Pydantic request/response models for users and JWT token pairs, all built on a strict, extra-forbidding base.
resource: src/vap/schemas/user.py
tags: [schemas, pydantic, validation, users, auth]
status: stable
---

# User and token schemas

## Purpose
Defines the wire shapes for user registration, profile/password updates, user output and the
token endpoints. Request models validate input at the API boundary before services run.

## Key behaviour / public API
- `StrictModel` (`src/vap/schemas/base.py`) is the base for every payload: `extra="forbid"`
  (unknown fields are rejected), `str_strip_whitespace=True` (strings trimmed),
  `strict=True` (no type coercion).
- `Password`: string, 8 to 128 characters, with `strip_whitespace=False` so a password is kept exactly as typed (the base model would otherwise trim it).
- `UserUpdate.preferred_language` is checked against the supported language list.
- `Email`: pydantic `EmailStr` followed by `str.lower`, so the stored/compared form is lowercase.
- `UserCreate`: `email`, `password`, optional `full_name` (1 to 200 chars).
- `UserUpdate`: optional `full_name` and `password`. A model validator rejects a body where no
  field was set (`"no fields to update"`). It has no `email` field, so sending one is a 422.
- `UserRead`: `id`, `email`, `full_name`, `is_active`, `is_superuser`, `created_at`.
  `from_attributes=True` so it can be built from the ORM `User`; `strict=False`.
- `RefreshRequest`: `refresh_token: str`.
- `TokenPair`: `access_token`, `refresh_token`, `token_type` defaulting to `"bearer"`;
  `strict=False`.

## Gotchas / decisions
- Strict mode means e.g. a number sent for `full_name` is rejected rather than coerced.
- `UserRead` and `TokenPair` relax strictness because they are built in code, not parsed from
  client input.
- Lowercasing happens only on `UserCreate.email`. Login normalises its own input in the service
  layer (`auth_service.login`).

## Related
- [Auth service](/doc/feature/service_auth.md)
- [User service](/doc/feature/service_user.md)
- [Auth routes](/doc/feature/api_routes_auth.md)
- [User routes](/doc/feature/api_routes_users.md)
- [Security](/doc/feature/core_security.md)
- [Architecture overview](/doc/feature/architecture_overview.md)
