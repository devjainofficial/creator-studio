#!/usr/bin/env bash
set -euo pipefail

cd "$(dirname "$0")"
if [ -f .env ]; then
  set -a
  # shellcheck disable=SC1091
  source .env
  set +a
fi

PORT="${PORT:-8000}"
echo "Starting Creator Studio OS live server on http://127.0.0.1:${PORT} ..."
exec python3 -m uvicorn server.app:app --host 0.0.0.0 --port "${PORT}"
