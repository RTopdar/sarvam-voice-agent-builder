---
type: Script
title: CLI admin commands
description: Operator commands `create-admin`, `seed-prices` and `seed-demo` run via `python -m vap.cli`.
resource: src/vap/cli.py
tags: [cli, admin, operations]
status: stable
---

# CLI admin commands

Run with `uv run python -m vap.cli <command>`.

- `create-admin --email ... --password ...`: creates a superuser. `--reset-password` also replaces the password of an existing user. Passwords are hashed by [core_security](/doc/feature/core_security.md) and never logged.
- `seed-prices`: inserts default price rows via [seed_prices](/doc/feature/seed_prices.md). Idempotent (existing keys are skipped).
- `seed-demo`: creates the demo app, agents and templates via [seed_demo](/doc/feature/seed_demo.md), once only. Logs `demo.seeded` with counts, or `demo.skipped`.

Called by [script_dev](/doc/feature/script_dev.md).
