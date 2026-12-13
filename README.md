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
Settings → About shows the frontend version, enabled server modules, licence and changelog. When supported, you can install the app there.

## Optional modules

Modules live behind a registry, not behind comments. `src/stacksprout/features/registry.py`
declares each optional capability with its configuration flag and router factory; anything
not enabled is never mounted, so the route genuinely returns 404.

| Module | Flag | What it adds |
| --- | --- | --- |
| `identity` | on by default, `STACKSPROUT_IDENTITY_ENABLED=0` to remove | Sign-in extras beyond email and password: email verification, password reset, OAuth providers (GitHub, Google, custom OIDC), passkeys, and the terms gate for accounts an OAuth provider created. Each part degrades on its own — password reset answers 404 until SMTP allows it. Platform administrators configure it under Settings → Identity. |
| `sso` | `STACKSPROUT_SSO_ENABLED=1` | Enterprise SSO: one OIDC provider per workspace, administrator configuration with test-before-enable, invitation-bound first sign-in, explicit account linking, and a session scoped to that workspace. | 
| `ai` | `STACKSPROUT_AI_ENABLED=1` | Conversation storage, an OpenAI-compatible `/api/v1/chat/completions` (streaming and not), usage metering. Ships disabled. |
| `billing` | `STACKSPROUT_BILLING_ENABLED=1` | Stripe Checkout and the hosted Billing Portal per workspace, with a signed webhook as the only writer of a paid plan. Needs both Stripe keys. |

Adding your own takes three steps — create `features/<name>/router.py`, add a config flag,
register a `Feature` entry — and needs no change to the router table. See
[CONTRIBUTING.md](CONTRIBUTING.md).

```bash
STACKSPROUT_AI_ENABLED=1 STACKSPROUT_LLM_BASE_URL=https://api.openai.com/v1 \
STACKSPROUT_LLM_API_KEY=sk-... stacksprout-api
curl -s localhost:8000/api/v1/system/health | python3 -m json.tool   # "features": ["ai"]
```

### Enterprise SSO

SSO needs the origin the identity provider will redirect back to:

```bash
STACKSPROUT_SSO_ENABLED=1 STACKSPROUT_PUBLIC_BASE_URL=https://app.example.com stacksprout-api
```

A workspace administrator then opens **Settings → Enterprise single sign-on**, enters the
Issuer URL, Client ID and secret, completes a test sign-in, and only then enables it. The
provider must support RS256 ID tokens, S256 PKCE and a confidential client
(`client_secret_basic` or `client_secret_post`); discovery is fetched over HTTPS from a
public address only.

`STACKSPROUT_SSO_REQUIRED_PLAN` (default `enterprise`) decides which workspace plan may
turn it on — set it to an empty string to offer SSO on every plan. An SSO session is
narrower than a normal one: it is valid for that one workspace, current only while the
configuration revision is unchanged, and cannot reach platform administration.

### Stripe billing

Billing needs both Stripe keys and the origin Checkout returns to:

```bash
STACKSPROUT_BILLING_ENABLED=1 \
STACKSPROUT_STRIPE_SECRET_KEY=sk_live_... \
STACKSPROUT_STRIPE_WEBHOOK_SECRET=whsec_... \
STACKSPROUT_STRIPE_PRICES="team=price_123,enterprise=price_456" \
STACKSPROUT_PUBLIC_BASE_URL=https://app.example.com stacksprout-api
```

Point Stripe's webhook at `POST /api/v1/billing/webhook` and subscribe to
`checkout.session.completed`, `customer.subscription.created|updated|deleted` and
`invoice.payment_failed`. The module stays unmounted unless both keys are present:
without the webhook secret no subscription could be verified, so Checkout would only
take a payment the deployment cannot honour.

A workspace administrator starts a purchase from the API —
`POST /api/v1/tenants/{id}/billing/checkout` with a plan name, and `/portal` for the
hosted Billing Portal. The price comes from `STACKSPROUT_STRIPE_PRICES`, never from the
client. The signed webhook is the only writer of a paid plan: an `active` or `trialing`
subscription grants the mapped plan, `canceled` / `unpaid` / `incomplete_expired` falls
back to `STACKSPROUT_BILLING_FREE_PLAN` (default `personal`), and `past_due` keeps the
plan while Stripe retries the card. Redelivery is a no-op, and an event can never move a
Stripe customer to another workspace.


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

## Development

```bash
make install          # uv sync + pnpm install, both from lockfiles
make dev              # API with reload + Vite dev server
make smoke            # exactly what CI runs: ruff, pytest, typecheck, tests, build, compose
make release-check    # assert the tree is ready to tag
```

- Backend: `ruff` (100 columns), `pytest`, async tests with one isolated SQLite database per test.
- Frontend: `strict` TypeScript, `tsc --noEmit`, vitest.
- Practice: business rules live in `service.py` / `auth.py`; routers only translate HTTP.
  New persistence goes behind `StorageBackend` with implementations in both backends.
- `pre-commit install` wires ruff and the frontend typecheck into your commits.

Details and commit conventions: [CONTRIBUTING.md](CONTRIBUTING.md). Security posture and
deployment hardening: [SECURITY.md](SECURITY.md).

## Releases

Versions follow SemVer; `CHANGELOG.md` follows Keep a Changelog. Pushing a `vX.Y.Z` tag
runs verification, publishes a multi-arch image to GHCR, packages the wheel/sdist, the
SPA bundle and a deployment bundle with `SHA256SUMS`, and opens a GitHub release whose
body is extracted from the changelog. `release.yml` fails if the tag and the
`pyproject.toml` version disagree.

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
| `STACKSPROUT_IDENTITY_ENABLED` | `true` | Sign-in extras (verification, reset, OAuth, passkeys); `false` removes the routes |
| `STACKSPROUT_AI_ENABLED` | `false` | Turns on the optional AI module |
| `STACKSPROUT_LLM_PROVIDER` | `openai_compat` | `openai_compat`, `deepseek`, `ollama`, `vllm` or `none` (module stays unmounted) |
| `STACKSPROUT_LLM_BASE_URL` | provider preset | Overrides the preset endpoint |
| `STACKSPROUT_ALLOW_LOCAL_PROVIDER_URLS` | `true` | Set to `false` to require a public model endpoint (pinned off in demo mode) |
| `STACKSPROUT_BILLING_ENABLED` | `false` | Turns on the Stripe billing module (needs both keys below) |
| `STACKSPROUT_STRIPE_SECRET_KEY` | — | Stripe secret key; without it the module stays unmounted |
| `STACKSPROUT_STRIPE_WEBHOOK_SECRET` | — | Signing secret for `POST /api/v1/billing/webhook` |
| `STACKSPROUT_STRIPE_PRICES` | — | `team=price_123,enterprise=price_456` — plan to Stripe price |
| `STACKSPROUT_BILLING_FREE_PLAN` | `personal` | Plan a workspace falls back to when a subscription ends |

## Layout

```
.github/workflows/        ci.yml (lint/tests/build/smoke), release.yml (tag -> image + release)
deploy/                    nginx reverse proxy, systemd units, deployment notes
scripts/                   dev.sh (hot reload), smoke.sh (local CI)
src/stacksprout/
  auth.py                 RBAC manager: users, sessions, workspaces, invitations, passkeys
  identity.py             identity provider configuration (OAuth, SMTP, SSO)
  service.py              application facade wired into every router
  features/               optional modules + registry (see "Optional modules")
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
