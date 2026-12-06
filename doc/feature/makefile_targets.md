---
type: Script
title: Makefile targets
description: Make entry points for dev, test, smoke and database start.
resource: Makefile
tags: [script, make, dev]
status: stable
---

# Makefile targets

| Target | Runs |
|---|---|
| `make dev` | [script_dev](/doc/feature/script_dev.md) |
| `make test`, `test-py`, `test-web` | [script_test](/doc/feature/script_test.md) |
| `make smoke` | [script_smoke](/doc/feature/script_smoke.md) |
| `make db` | `docker compose up -d postgres` (host port 5436) |

The line-cap check ([script_check_line_cap](/doc/feature/script_check_line_cap.md)) runs as a stage of `scripts/test.sh`, not as its own target.
