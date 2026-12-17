# Deployment notes

Three supported shapes, smallest first.

## 1. Single container (SQLite)

```bash
cp .env.example .env
docker compose up -d --build
docker compose logs -f app
```

Data lives in the `deltaseed-data` volume (`/data/deltaseed.db`, `/data/blobs`).
Back up that volume; it also holds `.master.key` unless you set `DELTASEED_MASTER_KEY`.

## 2. Container + PostgreSQL

```bash
docker compose -f docker-compose.yml -f compose.postgres.yml --profile postgres up -d
```

Set `DELTASEED_POSTGRES_RLS_ENABLED=true` (and optionally
`DELTASEED_POSTGRES_RLS_ROLE=<role>`) to enable per-tenant row-level security.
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
`ghcr.io/deltarag-studio/deltaseed:<tag>`. The deployment archive sets
`DELTASEED_IMAGE` to its release tag and uses SQLite by default. To run the published
image with PostgreSQL and Redis, load the overlays explicitly:

```bash
docker compose -f docker-compose.yml -f compose.ghcr.yml -f compose.postgres.yml \
  -f compose.redis.yml --profile postgres --profile redis up -d
```

## Upgrade from StackSprout

Stop the old application and back up the database, blob directory and `.master.key`
before pointing DeltaSeed at the existing data. If the deployment supplies a master
key through the environment, set `DELTASEED_MASTER_KEY` to the same value.

- Change `STACKSPROUT_*` settings to `DELTASEED_*` and rename `stacksprout.yaml`
  to `deltaseed.yaml` if you use the default configuration filename.
- For SQLite, set `DELTASEED_SQLITE_PATH` to the existing `stacksprout.db` and
  keep `DELTASEED_CAS_DIR` pointed at the existing blobs. In Compose, set the path
  in an override for the `app` service and map `deltaseed-data` to the existing volume.
- For PostgreSQL, keep the same DSN. With the Compose PostgreSQL overlay, keep the old
  `POSTGRES_USER`, `POSTGRES_PASSWORD` and `POSTGRES_DB` values, map `deltaseed-db`
  to the existing PostgreSQL volume and reuse the app data volume for blobs and its key file.
- Sign in again after switching to DeltaSeed because the session cookie name changed.
  Existing `ss_` API keys retain their scopes. Newly issued keys use `ds_`.

## Backup and restore

Stop application writers before taking a backup that includes both the database and
blobs. For SQLite, use the SQLite `.backup` command to capture a consistent database
file. For PostgreSQL, use `pg_dump --format=custom` and restore with `pg_restore
--exit-on-error` into an empty database. Recreate any configured database roles before
restoring. Copy the blob directory and `.master.key` from the same backup, or restore
the original `DELTASEED_MASTER_KEY` value from your secret manager.

Use a separate data directory or database to rehearse recovery. Open the restored
instance and verify sign-in, a workspace, an existing API key and a stored file
before switching production traffic.

## Behind a reverse proxy

`deploy/nginx/deltaseed.conf` terminates TLS and forwards to the app on loopback.
Keep `proxy_buffering off` for `/api/` so streaming responses are not delayed.
When the proxy is not on loopback, set `DELTASEED_TRUSTED_PROXY_IPS` so client IPs
(and the demo/login rate limiter) see the real address.

## As a system service

- `deploy/systemd/deltaseed.service` — runs the venv binary directly (paths in
  `ExecStart`/`EnvironmentFile` must match your install).
- `deploy/systemd/deltaseed-compose.service` — runs the compose stack with `--wait`.

## Operational checklist

- [ ] `DELTASEED_MASTER_KEY` set and stored in your secret manager
- [ ] `DELTASEED_ADMIN_TOKEN` or a registered administrator account
- [ ] `DELTASEED_ALLOW_OPEN_SIGNUP` decided (off for private products)
- [ ] Backups cover the database **and** the blob directory
- [ ] `DELTASEED_COOKIE_SECURE=true` once served over HTTPS
- [ ] `/api/v1/system/health` polled by your uptime monitor
