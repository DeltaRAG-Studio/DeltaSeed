from __future__ import annotations

from stacksprout.config import StorageConfig
from stacksprout.storage.base import StorageBackend
from stacksprout.storage.sqlite import SqliteStorage


def create_storage(cfg: StorageConfig) -> StorageBackend:
    if cfg.backend == "postgres":
        from stacksprout.storage.postgres import PostgresStorage

        return PostgresStorage(
            cfg.postgres_dsn,
            rls_enabled=cfg.postgres_rls_enabled,
            rls_role=cfg.postgres_rls_role,
        )
    if cfg.backend == "sqlite":
        return SqliteStorage(cfg.sqlite_path)
    raise ValueError(f"Unsupported storage backend: {cfg.backend}")
