#!/usr/bin/env bash
# Start API (foreground). Run frontend separately: cd frontend && npm run dev
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
cd "$ROOT"

if [[ ! -d .venv ]]; then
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

echo "API → http://127.0.0.1:8000  (docs /api/docs)"
echo "UI  → cd frontend && npm run dev → http://127.0.0.1:5173"
exec uvicorn app.main:app --app-dir backend --host 0.0.0.0 --port 8000 --reload
