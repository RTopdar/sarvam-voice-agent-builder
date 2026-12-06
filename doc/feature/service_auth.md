---
type: Service
title: Auth service
description: Registration, login, refresh-token rotation with reuse detection, and logout backed by hashed refresh tokens in the database.
resource: src/vap/services/auth_service.py
tags: [service, auth, jwt, refresh-token, security]
status: stable
---

# Auth service

## Purpose
Implements the account lifecycle for authentication: create a user, issue an access and
refresh token pair, rotate refresh tokens, and revoke them on logout.

## Key behaviour / public API
- `register(session, data: UserCreate) -> User`: hashes the password (in a worker thread, `asyncio.to_thread`) and commits. An
  `IntegrityError` (duplicate email) rolls back and raises `EmailTaken`.
- `login(session, settings, email, password) -> TokenPair`: normalises the email, verifies the
  password and requires `is_active`. Any failure raises `AuthError("Incorrect email or password")`.
- `refresh(session, settings, token) -> TokenPair`: decodes a refresh JWT, checks the stored
  row (jti and SHA-256 hash), then revokes the old row with a conditional `UPDATE ... WHERE id=:jti AND revoked_at IS NULL` and issues a new pair. Zero rows updated means a concurrent request already rotated it, so it takes the reuse path below.
- `logout(session, settings, token) -> None`: revokes the matching refresh row. Invalid or
  expired tokens return silently.
- `AuthError` (message safe to return to clients) and `EmailTaken` are the only exceptions.

## Gotchas / decisions
- **Timing equalisation:** when the email is unknown, the password is still verified against
  `security.DUMMY_HASH`, so response time does not reveal which emails exist.
- **Reuse detection:** presenting an already-revoked refresh token revokes every active refresh
  token for that user and then raises `AuthError`. Treated as token theft.
- `revoke_all_for_user(session, user_id)` is public; it is also called by [service_user](/doc/feature/service_user.md) after a password change. Argon2 hash and verify run via `asyncio.to_thread` so they never block the event loop.
- Expiry is checked after the revoke check, and only for rows that were not revoked.
- `_aware(dt)` attaches UTC when the datetime has no tzinfo. SQLite (used in tests) drops
  tzinfo while Postgres keeps it, so comparisons against `datetime.now(UTC)` need this.
- `refresh` sets `revoked_at` and calls `_issue_pair`, which commits both the revoke and the
  new row in one transaction.
- Only refresh tokens are stored (as SHA-256). Access tokens are stateless and cannot be
  revoked before their TTL ends.
- `logout` does not require the user to be active or to hold a valid access token.

## Related
- [Security](/doc/feature/core_security.md)
- [User repository](/doc/feature/repo_users.md)
- [User and token schemas](/doc/feature/schemas_user.md)
- [Auth routes](/doc/feature/api_routes_auth.md)
- [User models](/doc/feature/models_user_auth.md)
- [Config](/doc/feature/core_config.md)
