#!/usr/bin/env bash
# One-pass local verification: the same checks CI runs, minus the container build.
set -euo pipefail

cd "$(dirname "${BASH_SOURCE[0]}")/.."

printf '\n== backend: lint & tests ==\n'
uv run ruff check src/ tests/
uv run pytest -q tests/

printf '\n== frontend: typecheck, tests, build ==\n'
pnpm --dir frontend typecheck
pnpm --dir frontend test
pnpm --dir frontend build

printf '\n== compose: config validation ==\n'
docker compose -f docker-compose.yml -f compose.postgres.yml -f compose.redis.yml \
  --profile postgres --profile redis config --quiet

if [[ ${1:-} == --docker ]]; then
  printf '\n== container: build & health ==\n'
  docker compose up -d --build --wait --wait-timeout 180 app
  curl -fsS http://127.0.0.1:8000/api/v1/system/health
  docker compose down -v
fi

printf '\nAll checks passed.\n'
