#!/usr/bin/env bash
# Run every check, stop at the first failure. Flags: --py (backend only), --web (frontend only).
set -uo pipefail
cd "$(dirname "$0")/.."

run_py=1; run_web=1
case "${1:-}" in
  --py) run_web=0 ;;
  --web) run_py=0 ;;
  "") ;;
  *) echo "Usage: scripts/test.sh [--py|--web]" >&2; exit 2 ;;
esac

start=$SECONDS
stage() {
  local name=$1; shift
  echo; echo "=== STAGE: $name ==="
  if ! "$@"; then
    echo; echo "=== FAIL: $name ($((SECONDS - start))s) ==="
    exit 1
  fi
}
web() { (cd web && "$@"); }

if [ "$run_py" = 1 ]; then
  stage "ruff" uv run ruff check .
  stage "pyright" uv run pyright
  stage "pytest" uv run pytest -q
  stage "line cap" bash scripts/check_line_cap.sh
fi
if [ "$run_web" = 1 ]; then
  stage "web lint" web npm run lint
  stage "web typecheck" web npm run typecheck
  stage "web test" web npm test -- --run
  stage "web build" web npm run build
fi
echo; echo "=== PASS: all stages ($((SECONDS - start))s) ==="
