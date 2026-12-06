---
type: Infrastructure
title: GitHub Actions CI
description: CI workflow running the backend and web checks on every push and pull request.
resource: .github/workflows/ci.yml
tags: [ci, github-actions, infra]
status: stable
---

# GitHub Actions CI

`.github/workflows/ci.yml` runs on push and pull request with two jobs.

- `backend`: `uv sync`, then `ruff check .`, `pyright`, `pytest` and `scripts/check_line_cap.sh`. The tiktoken `o200k_base` encoding is prefetched into a cached `TIKTOKEN_CACHE_DIR` (`actions/cache`); a failed download only prints a warning. Tests use in-memory SQLite, so no Postgres service is needed.
- `web`: in `web/`, `npm ci`, `npm test -- --run`, `npm run lint`, `npm run typecheck`, `npm run build` on Node 22.

## Related
- [script_test](/doc/feature/script_test.md)
- [Testing suite](/doc/feature/tests_suite.md)
