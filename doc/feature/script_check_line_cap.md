---
type: Script
title: scripts/check_line_cap.sh
description: Fails when any source file in src/ or web/src/ exceeds 500 lines (AGENTS.md rule 5).
resource: scripts/check_line_cap.sh
tags: [script, lint, line-cap]
status: stable
---

# scripts/check_line_cap.sh

Checks `src/**/*.py` and `web/src/**/*.ts(x)` (excluding generated files and `node_modules`/`dist`) against a cap of 500 lines and exits 1 on any violation. Rule: AGENTS.md section 5.
