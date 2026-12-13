# StackSprout

A multi-tenant SaaS starter extracted from [DeltaRAG Studio](https://github.com/DeltaRAG-Studio/DeltaRAG).
Everything that made a production product possible is kept — accounts, workspaces,
roles, invitations, API keys, usage metering, deployment — and everything specific to
retrieval-augmented generation is gone.

Use it as the first commit of your next SaaS instead of rebuilding auth and tenancy.

## What you get

**Backend (FastAPI)**

| Area | Included |
| --- | --- |
| Accounts | Email + password, Passkey (WebAuthn), OAuth binding, email verification, password reset codes, session cookies with TTL |
| Tenancy | Workspaces, membership roles (`admin`/`member`/`viewer`/`pending`), switching, invite links, join links, per-workspace policy |
| Platform | First-admin bootstrap, admin user CRUD, access moderation, signup/session policy, admin token |
| API keys | Scoped `ss_…` keys, SHA-256 digest storage, per-workspace revocation, last-used tracking |
| Usage | Token usage events recorded per tenant/user/source/model, aggregated summary API |
| Files | Content-addressed blob store (local disk or S3-compatible), per-resource ACLs |
| Storage | SQLite by default; PostgreSQL with optional row-level security for production |
| Ops | Health/infrastructure endpoints, demo-mode guards, rate limiting, SSRF guard |

**Frontend (React 19 + Vite + Tailwind 4)**

Landing and sign-in, multi-step registration, legal pages, overview, member
directory, usage dashboard, workspace settings with API key management, seven UI
locales, light/dark themes, installable PWA shell.

**Optional AI module** — off by default (`STACKSPROUT_AI_ENABLED`). The configuration
surface and usage metering are already in place; wire in your own chat service without
touching the tenancy layer.

## Quick start

```bash
# 1. Backend (Python 3.11+)
python -m venv .venv && source .venv/bin/activate
pip install -e .
stacksprout-api            # http://127.0.0.1:8000

# 2. Frontend dev server (optional; the API also serves the built SPA)
cd frontend && pnpm install && pnpm dev
```

Open http://127.0.0.1:8000 on a fresh database: the first registration becomes the
platform administrator, so bind to loopback until that account exists.

### Docker

```bash
cp .env.example .env
docker compose up --build              # SQLite, single container
docker compose --profile postgres up --build
```

## Configuration

Every setting is an environment variable (`STACKSPROUT_*`) or a `stacksprout.yaml` file.
The full list lives in [`.env.example`](.env.example). The important ones:

| Variable | Default | Notes |
| --- | --- | --- |
| `STACKSPROUT_STORAGE_BACKEND` | `sqlite` | `postgres` for multi-instance deployments |
| `STACKSPROUT_POSTGRES_DSN` | — | Required when the backend is Postgres |
| `STACKSPROUT_POSTGRES_RLS_ENABLED` | `false` | Enables per-tenant row-level security |
| `STACKSPROUT_CACHE_BACKEND` | `memory` | `redis` when you run more than one worker |
| `STACKSPROUT_ALLOW_OPEN_SIGNUP` | `true` | Disable to require invitations |
| `STACKSPROUT_SESSION_TTL_HOURS` | `168` | Session cookie lifetime |
| `STACKSPROUT_BOOTSTRAP_TOKEN` | — | One-time token to create the first admin on a public host |
| `STACKSPROUT_ADMIN_TOKEN` | — | Static token for platform endpoints |
| `STACKSPROUT_MASTER_KEY` | auto-generated file | Encrypts stored provider secrets |
| `STACKSPROUT_AI_ENABLED` | `false` | Turns on the optional AI module |

## Layout

```
src/stacksprout/
  auth.py                 RBAC manager: users, sessions, workspaces, invitations, passkeys
  identity.py             identity provider configuration (OAuth, SMTP, SSO)
  service.py              application facade wired into every router
  config.py               settings models + environment overrides
  home_workspace.py       creates the workspace owned by a new account
  storage/                SQLite + PostgreSQL backends, CAS, event bus, tenant context
  interfaces/
    api.py                FastAPI app, router registration, SPA hosting
    deps.py               authentication → tenant resolution for every request
    routers/              auth, team, api keys, usage, settings, system, blobs
frontend/src/
  App.tsx                 routing
  components/layout       application shell
  pages/                  landing, overview, people, usage, settings
  stores/                 auth + workspace state
```

## Security notes

- The first account created on an empty database becomes the platform administrator.
  On a non-loopback host this requires `STACKSPROUT_BOOTSTRAP_TOKEN`.
- Passwords use PBKDF2 via `cryptography`; sessions are opaque tokens stored server-side.
- API keys are shown once and stored as SHA-256 digests.
- Set `STACKSPROUT_MASTER_KEY` in production; otherwise the key file is created next to
  the database and must be included in backups.
- The demo-mode guards (`STACKSPROUT_DEMO_MODE=1`) block writes — useful for a public
  preview instance.

## What was deliberately left behind

Document ingestion, parsing, chunking, embeddings, vector search, bi-temporal versioning,
MCP connectors, benchmarks, and the chat-with-your-docs experience. They were the reason
DeltaRAG exists, and they are not what a generic SaaS needs on day one.

## License

Apache-2.0 — same as the upstream project. See [LICENSE](LICENSE).
