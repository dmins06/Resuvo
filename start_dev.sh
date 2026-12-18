#!/usr/bin/env bash
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
BACKEND_PORT="${BACKEND_PORT:-8004}"
FRONTEND_PORT="${FRONTEND_PORT:-5176}"

export PATH="/home/dmin/.nvm/versions/node/v24.18.0/bin:$PATH"

BACKEND_PID=""
FRONTEND_PID=""

cleanup() {
  trap - INT TERM EXIT
  echo ""
  echo "Stopping Resuvo Backend and Frontend..."
  [ -n "$FRONTEND_PID" ] && kill -TERM "$FRONTEND_PID" 2>/dev/null || true
  [ -n "$BACKEND_PID" ] && kill -TERM "$BACKEND_PID" 2>/dev/null || true
  pkill -P $$ 2>/dev/null || true
  exit 0
}
trap cleanup INT TERM EXIT

cd "$ROOT_DIR"

if [ ! -x "./backend/.venv/bin/python" ] || ! ./backend/.venv/bin/python -c "import fastapi, uvicorn, pypdf" >/dev/null 2>&1; then
  echo "[Setup] Rebuilding backend/.venv for your host Python ($(python3 --version))..."
  rm -rf ./backend/.venv
  python3 -m venv ./backend/.venv
  ./backend/.venv/bin/pip install -q --upgrade pip
  ./backend/.venv/bin/pip install -r ./backend/requirements.txt
fi

echo "[1/2] Starting Resuvo Backend on http://127.0.0.1:${BACKEND_PORT} ..."
./backend/.venv/bin/python -m uvicorn app.main:app \
  --app-dir backend \
  --reload \
  --reload-dir backend/app \
  --host 127.0.0.1 \
  --port "${BACKEND_PORT}" &
BACKEND_PID=$!

for _ in $(seq 1 40); do
  if curl -sf "http://127.0.0.1:${BACKEND_PORT}/api/v1/health" >/dev/null 2>&1; then
    echo "      Backend is ready! (http://127.0.0.1:${BACKEND_PORT}/docs)"
    break
  fi
  if ! kill -0 "$BACKEND_PID" 2>/dev/null; then
    echo "[ERROR] Resuvo Backend exited unexpectedly." >&2
    exit 1
  fi
  sleep 0.3
done

echo "[2/2] Starting Resuvo Frontend on http://localhost:${FRONTEND_PORT} (proxy -> :${BACKEND_PORT}) ..."
VITE_PROXY_TARGET="http://127.0.0.1:${BACKEND_PORT}" \
  npm --prefix frontend run dev -- --port "${FRONTEND_PORT}" --host 127.0.0.1 &
FRONTEND_PID=$!

wait
