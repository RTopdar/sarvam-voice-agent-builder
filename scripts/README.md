# Scripts

- `dev.sh [--no-web]` - one-command local start (postgres, migrations, price seed, demo app seed (once only), admin bootstrap, API :8000, UI :5173). Logs in `.run/`. Ctrl-C stops everything. A new admin's random password is printed once; set `ADMIN_EMAIL`/`ADMIN_PASSWORD` to choose your own.
- `test.sh [--py|--web]` - all checks, stops at the first failure.
- `smoke.py` - API smoke of the admin flow against a running server. Needs `ADMIN_EMAIL` and `ADMIN_PASSWORD`; optional `BASE_URL`, `SMOKE_LIVE_PROBE=1` (needs `SARVAM_API_KEY` on the server).
- `check_line_cap.sh` - 500-line cap on source files.

`make dev | test | test-py | test-web | smoke | db` wrap these.

smoke.py reads the same `ADMIN_EMAIL`/`ADMIN_PASSWORD` as dev.sh. dev.sh prints a generated password only when it creates the admin; an existing admin's password is never printed.
