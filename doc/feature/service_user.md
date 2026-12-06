---
type: Service
title: User service
description: Applies a partial profile or password update to an existing user and commits it.
resource: src/vap/services/user_service.py
tags: [service, users, update]
status: stable
---

# User service

## Purpose
Applies a `UserUpdate` to a `User` loaded by the caller. It is the only write path for
changing user profile fields after registration.

## Key behaviour / public API
- `update_user(session, user, data: UserUpdate) -> User`:
  - Dumps only the fields the client actually sent (`exclude_unset=True`).
  - If `password` is present and not None, stores `hash_password(password)` in
    `hashed_password`. The plain value is never assigned to the model.
  - Sets every remaining key on the user with `setattr` (currently only `full_name`).
  - Adds to the session, commits, and returns the same `User`.

## Gotchas / decisions
- Relies on `UserUpdate` to limit the allowed keys. Any new field added to that schema
  would be copied onto the model automatically, so the schema is the access-control list.
- A password change hashes in a worker thread and then calls `revoke_all_for_user`, so every refresh token is revoked. Access tokens stay valid until their short TTL ends.
- Does not check `is_active`; the caller (the route) is responsible for authorisation.
- An explicit `full_name: null` is written as NULL, since the field is set.

## Related
- [User and token schemas](/doc/feature/schemas_user.md)
- [User repository](/doc/feature/repo_users.md)
- [Security](/doc/feature/core_security.md)
- [User routes](/doc/feature/api_routes_users.md)
- [User models](/doc/feature/models_user_auth.md)
