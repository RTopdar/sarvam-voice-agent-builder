---
type: Script
title: scripts/smoke.py
description: End-to-end API smoke test of the admin flow against a running server, with cleanup of created records.
resource: scripts/smoke.py
tags: [script, smoke, admin]
status: stable
---

# scripts/smoke.py

`make smoke` (`uv run python scripts/smoke.py`). Targets `BASE_URL` (default `http://localhost:8000`). Needs `ADMIN_EMAIL` and `ADMIN_PASSWORD`. Logs in, then exercises health, admin routes ([api_routes_admin](/doc/feature/api_routes_admin.md)) and records PASS/FAIL/SKIP per step. Created apps and agents are deactivated at the end. Exit code is non-zero on any failure. Usage notes: `scripts/README.md`.
