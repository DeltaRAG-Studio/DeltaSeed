#!/usr/bin/env bash
# Start the API and the Vite dev server side by side. Ctrl+C stops both.
set -euo pipefail

if [[ ${1:-} == --help || ${1:-} == -h ]]; then
  cat <<'HELP'
Usage: ./scripts/dev.sh

Starts the DeltaSeed API (hot reload) and the frontend dev server.
Requires uv, node, pnpm and curl; dependencies are installed from the lockfiles.

  DELTASEED_PORT            API port (default: 8000)
  DELTASEED_FRONTEND_PORT   Vite port (default: 5173)
  DELTASEED_DEV_DATA_DIR    Local data directory (default: data/dev)
HELP
  exit 0
fi

if (( $# > 0 )); then
  printf 'Unknown argument: %s. Run ./scripts/dev.sh --help.\n' "$1" >&2
  exit 2
fi

for command in uv node pnpm curl; do
  if ! command -v "$command" >/dev/null; then
    printf 'Missing required command: %s\n' "$command" >&2
    exit 1
  fi
done

cd "$(dirname "${BASH_SOURCE[0]}")/.."
project_dir="$PWD"
data_dir="${DELTASEED_DEV_DATA_DIR:-$project_dir/data/dev}"
api_port="${DELTASEED_PORT:-8000}"
web_port="${DELTASEED_FRONTEND_PORT:-5173}"

mkdir -p "$data_dir"
export DELTASEED_HOST=127.0.0.1
export DELTASEED_PORT="$api_port"
export DELTASEED_STORAGE_BACKEND=sqlite
export DELTASEED_SQLITE_PATH="$data_dir/deltaseed.db"
export DELTASEED_CAS_DIR="$data_dir/blobs"
export DELTASEED_COOKIE_SECURE=false

if [[ ! -d frontend/node_modules ]]; then
  printf 'Installing frontend dependencies...\n'
  pnpm --dir frontend install --frozen-lockfile
fi

pids=()
cleanup() {
  for pid in "${pids[@]}"; do
    kill "$pid" 2>/dev/null || true
  done
  wait 2>/dev/null || true
}
trap cleanup EXIT INT TERM

printf 'API   http://127.0.0.1:%s\n' "$api_port"
uv run uvicorn deltaseed.interfaces.api:app --host 127.0.0.1 --port "$api_port" --reload &
pids+=($!)

printf 'Web   http://127.0.0.1:%s\n' "$web_port"
pnpm --dir frontend dev --port "$web_port" &
pids+=($!)

for _ in $(seq 1 60); do
  if curl -fsS --max-time 2 "http://127.0.0.1:$api_port/api/v1/system/health" >/dev/null; then
    printf 'Ready. Press Ctrl+C to stop.\n'
    break
  fi
  sleep 1
done

wait
