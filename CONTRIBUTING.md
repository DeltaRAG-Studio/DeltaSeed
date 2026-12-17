# Contributing

## Setup

```bash
make install      # uv sync + pnpm install, both from lockfiles
make dev          # API with reload + Vite dev server
```

Requires Python 3.11+, [uv](https://docs.astral.sh/uv/), Node 22+ and pnpm 12+.

## Before you push

```bash
make smoke        # ruff, pytest, typecheck, frontend tests, build, compose validation
```

CI runs the same checks plus a container build and a live smoke test. A pull request that
skips them will fail on `ci.yml`, not on review.

CI also runs the storage contracts against PostgreSQL 17. To run them locally, set
`DELTASEED_TEST_POSTGRES_DSN` to a disposable database where the test user can create
schemas and roles, then run `uv run --extra dev pytest -q tests/test_storage_contract.py`.
Each PostgreSQL test creates and removes its own schema. Without the DSN the SQLite
contracts still run.

## Conventions

**Commits** follow [Conventional Commits](https://www.conventionalcommits.org/):
`feat:`, `fix:`, `docs:`, `refactor:`, `test:`, `build:`, `ci:`, `chore:`.
The subject is imperative and lower-case; the body explains why, not what.

**Branches**: `main` is always releasable. Work on `feat/<topic>`, `fix/<topic>` or
`docs/<topic>` and open a pull request against `main`.

**Python**: ruff enforces a 100-column line length. Public functions carry type hints.
Business rules live in `service.py` / `auth.py`, not in routers; a router translates HTTP
to a service call and back. New persistence belongs behind `StorageBackend`, with an
implementation in both `sqlite.py` and `postgres.py`.

**TypeScript**: `strict` is on and `tsc --noEmit` runs in CI. Shared HTTP access goes
through `api/client.ts`; components do not call `fetch` directly.

**Tests**: every behavioural change needs a test that fails without it. Backend tests
use the `client` fixture (an isolated SQLite database per test) — never the developer's
`data/` directory. Frontend tests are colocated as `*.test.ts(x)`.

**Migrations**: `StorageBackend` changes ship with an idempotent forward path for both
backends. Never rewrite a released schema in place.

## Releasing

1. Move `[Unreleased]` entries in `CHANGELOG.md` under a new `## [x.y.z] - YYYY-MM-DD`
   heading; keep an empty `[Unreleased]` at the top.
2. Bump the version in `pyproject.toml`. `release.yml` fails the build when the tag and
   the package version disagree.
3. Commit, then tag: `git tag vX.Y.Z && git push origin vX.Y.Z`.

The tag triggers verification, the multi-arch image push to GHCR, artifact packaging,
and a GitHub release whose body is extracted from `CHANGELOG.md`.
