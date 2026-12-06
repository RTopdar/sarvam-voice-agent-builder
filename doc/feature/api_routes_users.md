---
type: API
title: User routes
description: Self-service and superuser user endpoints under /api/v1/users, plus the v1 router that mounts them.
resource: src/vap/api/v1/users.py
tags: [api, users, superuser, soft-delete, routes]
status: stable
---

# User routes (`/api/v1/users`)

## Purpose
Read and update users, with superuser-only access to other accounts. `src/vap/api/v1/router.py` builds the `/api/v1` router and includes the auth and users routers.

## Key behaviour / public API

| Method | Path | Gate | Success | Errors |
|--------|------|------|---------|--------|
| GET | `/api/v1/users/me` | any active user | 200, `UserRead` | 401 (see [deps](/doc/feature/api_deps.md)) |
| PATCH | `/api/v1/users/me` | any active user | 200, `UserRead` | 401 |
| GET | `/api/v1/users/{user_id}` | superuser | 200, `UserRead` | 403, 404 `User not found` |
| PATCH | `/api/v1/users/{user_id}` | superuser | 200, `UserRead` | 403, 404 |
| DELETE | `/api/v1/users/{user_id}` | superuser | 204 | 403, 404 |

Notes:
- `/me` is declared before `/{user_id}`, so the literal path matches first.
- PATCH on `/me` and `/{user_id}` both delegate to `user_service.update_user`. The `/me` variant uses the authenticated user; the other loads the user by ID first.
- Superuser gating is applied with `dependencies=[Depends(require_superuser)]`, so it runs before the handler body.

## Soft delete
`DELETE /{user_id}` does not remove the row. It sets `is_active = False` and commits. The comment in code says this keeps foreign-key history intact. Because `get_current_user` rejects inactive users, the account loses access on its next request. The endpoint returns 204 each time, including when called again on an already inactive user.

## Gotchas / decisions
- No check stops a superuser from deactivating their own account, or the last superuser.
- This file's router has prefix `/users`. `router.py` adds `/api/v1` when it includes this router.

## Related
- [Auth routes](/doc/feature/api_routes_auth.md)
- [API dependencies](/doc/feature/api_deps.md)
- [User service](/doc/feature/service_user.md)
- [User repository](/doc/feature/repo_users.md)
- [User schemas](/doc/feature/schemas_user.md)
- [User model](/doc/feature/models_user_auth.md)
