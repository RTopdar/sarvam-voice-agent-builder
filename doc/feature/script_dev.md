---
type: Script
title: scripts/dev.sh
description: One-command local start: Postgres, migrations, price seed, admin account, API on :8000 and web UI on :5173.
resource: scripts/dev.sh
tags: [script, dev, operations]
status: stable
---

# scripts/dev.sh

Start with `make dev`. Steps: checks tools (Node >= 22 for the web), starts Postgres (`docker compose`), runs `alembic upgrade head`, `vap.cli seed-prices`, `vap.cli seed-demo` (once only) ([cli_admin_commands](/doc/feature/cli_admin_commands.md)), creates the admin if missing, runs `npm ci` in `web/` when needed, then starts uvicorn (`vap.main:create_app`, port 8000) and Vite (port 5173). Logs go to `.run/`. A new `.env` gets a generated `JWT_SECRET` (the example file leaves it blank), and `.env` is always set to mode 600. The admin-exists check lowercases `ADMIN_EMAIL` because stored emails are lowercase.

Voice calls need `SARVAM_API_KEY` in `.env` (or `VOICE_PROVIDERS=stub`); the script prints a note when neither is set. Restart it after editing `.env`.
