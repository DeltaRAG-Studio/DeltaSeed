from __future__ import annotations

from deltaseed.config import StorageConfig
from deltaseed.storage.base import StorageBackend
from deltaseed.storage.sqlite import SqliteStorage


def create_storage(cfg: StorageConfig) -> StorageBackend:
    if cfg.backend == "postgres":
        from deltaseed.storage.postgres import PostgresStorage

        return PostgresStorage(
            cfg.postgres_dsn,
            rls_enabled=cfg.postgres_rls_enabled,
            rls_role=cfg.postgres_rls_role,
        )
    if cfg.backend == "sqlite":
        return SqliteStorage(cfg.sqlite_path)
    raise ValueError(f"Unsupported storage backend: {cfg.backend}")
