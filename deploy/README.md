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

Add Redis to share the event bus between instances:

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

## Run multiple instances

Use the same PostgreSQL database for every instance so account, session, workspace
and usage changes are visible across replicas. Use the same Redis endpoint for the
event bus. Keep the public origin, feature flags and `DELTASEED_MASTER_KEY` identical
across replicas. Point them all at the same durable blob storage. The single-host
Compose stack shares the `deltaseed-data` volume. Across hosts, use a shared mount
or configure every instance to use the same S3-compatible bucket and credentials.
If moving existing files to a bucket, verify the existing blob objects are available
there before directing traffic to replicas on other hosts.

For two replicas on one host, Compose assigns distinct loopback ports. Start one
instance first to initialize the database and complete the initial administrator setup.
Set `DELTASEED_BOOTSTRAP_TOKEN` for a fresh database and use a fixed release tag for
`DELTASEED_IMAGE`.

```bash
stack=(docker compose -f docker-compose.yml -f compose.ghcr.yml -f compose.postgres.yml
  -f compose.redis.yml -f compose.replicas.yml --profile postgres --profile redis)
"${stack[@]}" up -d --wait --scale app=1
# Complete initial administrator setup here before adding a second instance.
"${stack[@]}" up -d --wait --scale app=2
"${stack[@]}" port --index 1 app 8000
"${stack[@]}" port --index 2 app 8000
```

Put both returned addresses in the reverse proxy's `deltaseed_upstream` block.
Refresh that block when Compose recreates containers, since their host ports are
assigned at startup. Verify `/api/v1/system/health` on both instances before routing
traffic. Sign in through the public origin and confirm that the same session, workspace
and uploaded avatar are available on both backends. Redis shares events. The built-in
rate limiter is per process, so a deployment that needs a shared rate limit can set it
at the reverse proxy.

## Upgrade and roll back

1. Record the deployed image tag and current configuration. Take a matching backup
   of the database, blobs and master key, then rehearse the upgrade and rollback on a
   restored copy. Verify the old version can still read data written by the new version
   before planning a rolling upgrade or an image-only rollback.
2. With compatible versions, remove one replica from the reverse proxy, let its
   in-flight requests finish, and replace it with the new image. Check health, sign-in,
   an existing API key and a stored file before returning it to rotation. Repeat for
   the other replicas. Run old and new replica groups separately during the transition
   if the deployment system updates all containers in one Compose service together.
   For incompatible versions, stop application writers before running the upgrade.
3. If an upgrade fails, route traffic back to the old replicas when the shared data
   remains compatible. If the old release cannot use the upgraded data, stop writers,
   restore the pre-upgrade database and blob backup into separate locations, and
   start the old image with the matching configuration and master key. Verify it
   before switching traffic. Writes made after the backup are outside that restore point.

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
