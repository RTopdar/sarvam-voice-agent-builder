# Scripts

- `dev.sh [--no-web]` - one-command local start (postgres, migrations, price seed, demo app seed (once only), admin bootstrap, API :8000, UI :5173). Logs in `.run/`. Ctrl-C stops everything. A new admin's random password is printed once; set `ADMIN_EMAIL`/`ADMIN_PASSWORD` to choose your own.
- `test.sh [--py|--web]` - all checks, stops at the first failure.
- `smoke.py` - API smoke of the admin flow against a running server. Needs `ADMIN_EMAIL` and `ADMIN_PASSWORD`; optional `BASE_URL`, `SMOKE_LIVE_PROBE=1` (needs `SARVAM_API_KEY` on the server). `smoke.py --ws` runs only one voice call over the WebSocket: by default against a server started with `VOICE_PROVIDERS=stub`; with `SMOKE_LIVE=1` against real providers (one call, 30 s cap). The server picks the providers, so a live server spends even without `SMOKE_LIVE`.
- `live/run_all.py` (`make live`) - every `live/check_*.py` in order under one INR 15 cap, PASS/FAIL/SKIP per check; needs `VAP_LIVE=1`. `check_ws_call` also needs a running server, `ADMIN_EMAIL` and `ADMIN_PASSWORD`.
- `live_check_sarvam.py` - opt-in live check, not part of any test run. Needs `RUN_LIVE=1` and `SARVAM_API_KEY` in the environment. Spends real quota: exactly 1 short streamed LLM call (`sarvam-105b` with every `ModelParams` field) and 2 tiny TTS calls (a `bulbul:v4-flash` and a `bulbul:v3` speaker pattern). Prints PASS/FAIL per call, never the key. Run: `RUN_LIVE=1 SARVAM_API_KEY=... uv run python scripts/live_check_sarvam.py`.
- `live/_guard.py` - `require_live(name)` (opt-in via `VAP_LIVE=1`, else logs SKIP and exits 0) and `SpendGuard` (hard caps on audio seconds, TTS chars, LLM calls and INR) used by every live check. `spikes/` holds opt-in measurement scripts (`make_fixtures.py`, `tts_stream.py`); run with `VAP_LIVE=1 uv run python scripts/spikes/<name>.py`.
- `check_line_cap.sh` - 500-line cap on source files.

`make dev | test | test-py | test-web | smoke | db` wrap these.

smoke.py reads the same `ADMIN_EMAIL`/`ADMIN_PASSWORD` as dev.sh. dev.sh prints a generated password only when it creates the admin; an existing admin's password is never printed.
