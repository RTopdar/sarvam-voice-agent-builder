---
type: Module
title: User repository
description: Read-only SQLAlchemy lookups for users and refresh tokens by email, id or token jti.
resource: src/vap/repositories/users.py
tags: [repository, database, users, sqlalchemy]
status: stable
---

# User repository

## Purpose
Thin data-access functions over `User` and `RefreshToken`, so services do not write queries
inline. The module only reads; all writes happen in the service layer.

## Key behaviour / public API
- `get_by_email(session, email) -> User | None`: `WHERE email = :email`, first match.
  Matching is exact, so callers must pass a normalised (lowercase) address.
- `get_by_id(session, user_id: UUID) -> User | None`: uses `session.get` (identity map aware).
- `get_refresh_token(session, jti: UUID) -> RefreshToken | None`: primary-key lookup. The
  refresh token row `id` is the JWT `jti`.

## Gotchas / decisions
- No filtering on `is_active`; callers check it themselves (auth and user services do).
- No locking: a refresh-token row fetched here is not `SELECT ... FOR UPDATE`, so two concurrent
  refreshes of the same token are not serialised at this layer.

## Related
- [Auth service](/doc/feature/service_auth.md)
- [User service](/doc/feature/service_user.md)
- [User models](/doc/feature/models_user_auth.md)
- [Architecture overview](/doc/feature/architecture_overview.md)
