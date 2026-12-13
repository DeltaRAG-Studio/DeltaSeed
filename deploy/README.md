# Deployment notes

Three supported shapes, smallest first.

## 1. Single container (SQLite)

```bash
cp .env.example .env
docker compose up -d --build
docker compose logs -f app
```

Data lives in the `stacksprout-data` volume (`/data/stacksprout.db`, `/data/blobs`).
Back up that volume; it also holds `.master.key` unless you set `STACKSPROUT_MASTER_KEY`.

## 2. Container + PostgreSQL

```bash
docker compose -f docker-compose.yml -f compose.postgres.yml --profile postgres up -d
```

Set `STACKSPROUT_POSTGRES_RLS_ENABLED=true` (and optionally
`STACKSPROUT_POSTGRES_RLS_ROLE=<role>`) to enable per-tenant row-level security.
The role must be a SQL identifier; policies use `app.tenant_id`.

Add Redis when you run more than one worker:

```bash
docker compose -f docker-compose.yml -f compose.postgres.yml -f compose.redis.yml \
  --profile postgres --profile redis up -d
```

## 3. Published image

```bash
docker compose -f docker-compose.yml -f compose.ghcr.yml up -d
```

`compose.ghcr.yml` drops the local build and pulls
`ghcr.io/deltarag-studio/stacksprout:<tag>`.

## Behind a reverse proxy

`deploy/nginx/stacksprout.conf` terminates TLS and forwards to the app on loopback.
Keep `proxy_buffering off` for `/api/` so streaming responses are not delayed.
When the proxy is not on loopback, set `STACKSPROUT_TRUSTED_PROXY_IPS` so client IPs
(and the demo/login rate limiter) see the real address.

## As a system service

- `deploy/systemd/stacksprout.service` — runs the venv binary directly (paths in
  `ExecStart`/`EnvironmentFile` must match your install).
- `deploy/systemd/stacksprout-compose.service` — runs the compose stack with `--wait`.

## Operational checklist

- [ ] `STACKSPROUT_MASTER_KEY` set and stored in your secret manager
- [ ] `STACKSPROUT_ADMIN_TOKEN` or a registered administrator account
- [ ] `STACKSPROUT_ALLOW_OPEN_SIGNUP` decided (off for private products)
- [ ] Backups cover the database **and** the blob directory
- [ ] `STACKSPROUT_COOKIE_SECURE=true` once served over HTTPS
- [ ] `/api/v1/system/health` polled by your uptime monitor
