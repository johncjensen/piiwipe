#!/usr/bin/env bash
# Single-command local dev: API + SvelteKit UI (Ctrl+C stops both).
set -euo pipefail

ROOT="$(cd "$(dirname "$0")/.." && pwd)"
cd "$ROOT"

API_PID=""
UI_PID=""

cleanup() {
  local code=$?
  trap - EXIT INT TERM
  if [[ -n "${UI_PID}" ]] && kill -0 "${UI_PID}" 2>/dev/null; then
    kill "${UI_PID}" 2>/dev/null || true
  fi
  if [[ -n "${API_PID}" ]] && kill -0 "${API_PID}" 2>/dev/null; then
    kill "${API_PID}" 2>/dev/null || true
  fi
  # Vite / uvicorn may leave children
  wait 2>/dev/null || true
  exit "${code}"
}
trap cleanup EXIT INT TERM

if [[ ! -d .venv ]]; then
  echo "Creating .venv and installing backend deps…"
  python3 -m venv .venv
  # shellcheck disable=SC1091
  source .venv/bin/activate
  pip install -e ".[dev]"
else
  # shellcheck disable=SC1091
  source .venv/bin/activate
fi

export PIIWIPE_DATA_DIR="${PIIWIPE_DATA_DIR:-$ROOT/data}"
export PIIWIPE_PLAYBOOKS_DIR="${PIIWIPE_PLAYBOOKS_DIR:-$ROOT/playbooks}"
export PIIWIPE_CORS_ORIGINS="${PIIWIPE_CORS_ORIGINS:-http://localhost:5173,http://127.0.0.1:5173}"
export PIIWIPE_DEBUG="${PIIWIPE_DEBUG:-true}"

if [[ ! -d frontend/node_modules ]]; then
  echo "Installing frontend deps…"
  (cd frontend && npm install)
fi

echo ""
echo "  API  → http://127.0.0.1:8000  (docs /api/docs)"
echo "  UI   → http://127.0.0.1:5173"
echo "  Ctrl+C to stop both"
echo ""

uvicorn app.main:app --app-dir backend --host 0.0.0.0 --port 8000 --reload &
API_PID=$!

(cd frontend && npm run dev -- --host 127.0.0.1 --port 5173) &
UI_PID=$!

# If either exits, tear down the other
while kill -0 "${API_PID}" 2>/dev/null && kill -0 "${UI_PID}" 2>/dev/null; do
  sleep 1
done

if ! kill -0 "${API_PID}" 2>/dev/null; then
  echo "API exited unexpectedly." >&2
  exit 1
fi
if ! kill -0 "${UI_PID}" 2>/dev/null; then
  echo "Frontend exited unexpectedly." >&2
  exit 1
fi
