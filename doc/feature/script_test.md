---
type: Script
title: scripts/test.sh
description: Runs every check in order and stops at the first failure: backend (ruff, pyright, pytest) and web (lint, typecheck, test, build).
resource: scripts/test.sh
tags: [script, test, ci]
status: stable
---

# scripts/test.sh

`make test` runs all stages. `--py` (`make test-py`) runs backend only, `--web` (`make test-web`) frontend only. Stages: `uv run ruff check .`, `uv run pyright`, `uv run pytest -q`, then in `web/`: `npm run lint`, `npm run typecheck`, `npm test -- --run`, `npm run build`.
