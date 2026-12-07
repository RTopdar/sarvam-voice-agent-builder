#!/usr/bin/env bash
# One-command local start: postgres, migrations, seed, admin, API (:8000) and web UI (:5173).
# Run it from anywhere; it always works from the repository root. It stays in the foreground and
# Ctrl-C stops the API and the web dev server together. Steps, in order: check tools, make .env,
# check ports, start postgres, migrate, seed prices and demo data, create the admin, start servers.
set -euo pipefail
cd "$(dirname "$0")/.."

usage() {
  cat <<USAGE
Usage: scripts/dev.sh [--no-web] [--help]
  --no-web   start only postgres + API, skip the frontend
Env: ADMIN_EMAIL / ADMIN_PASSWORD choose the bootstrap admin (default admin@example.com + random password).
USAGE
}

WEB=1
for arg in "$@"; do
  case "$arg" in
    --no-web) WEB=0 ;;
    --help | -h) usage; exit 0 ;;
    *) echo "unknown option: $arg" >&2; usage >&2; exit 2 ;;
  esac
done

die() { echo "ERROR: $*" >&2; exit 1; }
# fail early with an install hint, instead of a cryptic error halfway through the run
need() { command -v "$1" >/dev/null 2>&1 || die "'$1' not found. $2"; }

need uv "Install: https://docs.astral.sh/uv/"
need npm "Install Node.js >= 22 (includes npm)."
need node "Install Node.js >= 22."
need curl "Install curl."
need python3 "Install Python 3."
need grep "Install grep."
need docker "Install Docker (with the compose plugin)."
node_major=$(node -p 'process.versions.node.split(".")[0]')
[ "$node_major" -ge 22 ] || die "node >= 22 required (found $(node -v))"

# true when something already listens on the port (checked on IPv4 and IPv6)
port_busy() { (exec 3<>"/dev/tcp/127.0.0.1/$1") 2>/dev/null || (exec 3<>"/dev/tcp/::1/$1") 2>/dev/null; }

# first run only: copy the example env and give it a fresh JWT secret; an existing .env is never overwritten
if [ ! -f .env ]; then
  [ -f .env.example ] || die ".env.example missing"
  secret=$(openssl rand -hex 32 2>/dev/null || python3 -c 'import secrets; print(secrets.token_hex(32))')
  sed "s/^JWT_SECRET=.*/JWT_SECRET=${secret}/" .env.example > .env
  grep -qE '^JWT_SECRET=[0-9a-f]{64}$' .env || die "failed to set JWT_SECRET in .env"
  echo "Created .env with a generated JWT_SECRET."
fi
chmod 600 .env  # the file holds the JWT secret and API keys, so only its owner may read it
# the stack starts without a key, but voice calls do not work: warn, unless the offline stubs are chosen
if ! grep -qE '^SARVAM_API_KEY=[^[:space:]#]' .env && ! grep -qE '^VOICE_PROVIDERS=stub' .env; then
  echo "NOTE: SARVAM_API_KEY is empty in .env. Voice calls need it (or set VOICE_PROVIDERS=stub); latency probes"
  echo "      and the live model list need it too. Restart this script after editing .env."
fi

# 5436 in use is fine when it is our own compose postgres.
if [ -z "$(docker compose ps --status running -q postgres 2>/dev/null)" ] && port_busy 5436; then
  die "port 5436 is already in use by something other than this project's postgres"
fi
port_busy 8000 && die "port 8000 is already in use"
[ "$WEB" = 1 ] && port_busy 5173 && die "port 5173 is already in use"

# starts the compose postgres (host port 5436); the health check below waits until it accepts connections
docker compose up -d postgres
echo -n "Waiting for postgres"
for _ in $(seq 1 30); do
  cid=$(docker compose ps -q postgres)
  state=$(docker inspect -f '{{.State.Health.Status}}' "$cid" 2>/dev/null || true)
  [ "$state" = healthy ] && break
  echo -n "."; sleep 2
done
echo
[ "${state:-}" = healthy ] || die "postgres not healthy after 60s (docker compose logs postgres)"

[ -d .venv ] || uv sync
uv run alembic upgrade head  # schema
uv run python -m vap.cli seed-prices  # price table the ledger costs use
uv run python -m vap.cli seed-demo  # demo app and agents

# the admin is created only once: an existing account with this email is left untouched
admin_email="${ADMIN_EMAIL:-admin@example.com}"
# small Python one-off that prints yes or no; the email goes in through the environment, not the code
admin_exists=$(ADMIN_CHECK_EMAIL="${admin_email,,}" uv run python - <<'PY'
import asyncio, os
from vap.core.config import get_settings
from vap.db.engine import make_engine, make_session_factory
from vap.repositories import users

async def main() -> None:
    engine = make_engine(get_settings().database_url)
    try:
        async with make_session_factory(engine)() as s:
            print("yes" if await users.get_by_email(s, os.environ["ADMIN_CHECK_EMAIL"]) else "no")
    finally:
        await engine.dispose()

asyncio.run(main())
PY
)
if [ "$admin_exists" = yes ]; then
  echo "Admin $admin_email already exists; left untouched."
else
  generated=0
  # no password given: make a random one, printed once below so the operator can log in
  if [ -z "${ADMIN_PASSWORD:-}" ]; then
    ADMIN_PASSWORD=$(python3 -c 'import secrets; print(secrets.token_urlsafe(16))')
    generated=1
  fi
  # shortcut: the cli only takes --password on argv, so it is briefly visible in `ps`; fine for local dev.
  if ! admin_err=$(uv run python -m vap.cli create-admin --email "$admin_email" \
    --password "$ADMIN_PASSWORD" 2>&1 >/dev/null); then
    die "create-admin failed: ${admin_err//"$ADMIN_PASSWORD"/***}"
  fi
  echo "Created admin: $admin_email"
  [ "$generated" = 1 ] && echo "Generated admin password (shown once): $ADMIN_PASSWORD"
  unset ADMIN_PASSWORD
fi

if [ "$WEB" = 1 ] && [ ! -d web/node_modules ]; then
  (cd web && npm ci)
fi

mkdir -p .run  # logs for the two servers go here

pids=()
# runs on exit or Ctrl-C: ask every server process group to stop, wait briefly, then force-kill
cleanup() {
  trap - EXIT INT TERM
  for pid in "${pids[@]:-}"; do
    [ -n "$pid" ] && kill -- "-$pid" 2>/dev/null || true
  done
  for _ in $(seq 1 20); do
    alive=0
    for pid in "${pids[@]:-}"; do
      [ -n "$pid" ] && kill -0 "$pid" 2>/dev/null && alive=1
    done
    [ "$alive" = 0 ] && break
    sleep 0.5
  done
  for pid in "${pids[@]:-}"; do
    [ -n "$pid" ] && kill -9 -- "-$pid" 2>/dev/null || true
  done
  wait 2>/dev/null || true
}
trap cleanup EXIT
trap 'exit 130' INT TERM

# setsid gives each child its own process group so the whole tree (reload workers, vite) dies together.
setsid uv run uvicorn vap.main:create_app --factory --reload --port 8000 --ws-max-size 16000 >.run/api.log 2>&1 &
pids+=($!)
if [ "$WEB" = 1 ]; then
  (cd web && exec setsid npm run dev >../.run/web.log 2>&1) &
  pids+=($!)
fi

# poll the API health endpoint for up to about a minute before declaring the start failed
echo -n "Waiting for API"
ok=0
for _ in $(seq 1 30); do
  kill -0 "${pids[0]}" 2>/dev/null || { echo; die "API process exited (see .run/api.log)"; }
  if curl -fsS http://localhost:8000/health 2>/dev/null | grep -q '"ok"'; then ok=1; break; fi
  echo -n "."; sleep 2
done
echo
[ "$ok" = 1 ] || die "API not healthy after 60s (see .run/api.log)"

[ "$WEB" = 1 ] && echo "UI:       http://localhost:5173"
echo "API docs: http://localhost:8000/docs"
echo "Logs: .run/api.log .run/web.log. Ctrl-C to stop."
wait
