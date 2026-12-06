---
type: Data Model
title: User and RefreshToken models
description: The user table and the refresh_token table, where the token id doubles as the JWT jti and only a hash is stored.
resource: src/vap/models/user.py
tags: [models, auth, user, refresh-token, jwt]
status: stable
---

# User and RefreshToken models

## Purpose

Persistence for accounts and refresh-token sessions. Both models are defined here; the auth flow that uses them lives in the service layer.

## User (table `user`)

| Field | Type | Constraints |
|---|---|---|
| `email` | str | unique, indexed |
| `hashed_password` | str | required |
| `full_name` | str or None | optional |
| `is_active` | bool | default `True` |
| `is_superuser` | bool | default `False`; admin role gate |
| `preferred_language` | str or None | optional, added in the admin foundation migration |

Inherits `id`, `created_at`, `updated_at` from `IdTimestamps`.

## RefreshToken (table `refresh_token`)

| Field | Type | Constraints |
|---|---|---|
| `id` | UUID | primary key; same value as the JWT `jti` |
| `user_id` | UUID | FK to `user.id`, indexed, `ON DELETE CASCADE` |
| `token_hash` | str | SHA-256 of the token; the raw token is never stored |
| `expires_at` | tz-aware datetime | required |
| `revoked_at` | tz-aware datetime or None | `None` means not revoked |

Does not inherit `IdTimestamps`, so it has no `created_at` or `updated_at`. Its `id` is supplied by the caller (no uuid7 default).

## Gotchas and decisions

- Only the hash of a refresh token is persisted. A database leak does not expose usable tokens.
- Because `id` is the `jti`, a token can be looked up and revoked by its id without hashing.
- Deleting a user removes their refresh tokens at the database level (`ondelete="CASCADE"`).

## Related

- [Base model and enums](/doc/feature/models_base_enums.md)
- [Auth service](/doc/feature/service_auth.md)
- [User service](/doc/feature/service_user.md)
- [Security](/doc/feature/core_security.md)
- [User repository](/doc/feature/repo_users.md)
