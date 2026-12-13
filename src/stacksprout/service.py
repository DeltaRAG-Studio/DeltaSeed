"""Application service facade.

Every HTTP router receives one ``StackSproutService``. It owns the durable pieces a
SaaS needs — storage, tenant/RBAC state, API keys, usage accounting, blob storage —
and nothing else. Product features (chat, uploads, ...) are layered on top by routers.
"""

from __future__ import annotations

import logging
import uuid
from pathlib import Path
from typing import Any

from stacksprout import __version__
from stacksprout.auth import RBACManager
from stacksprout.config import StackSproutConfig, enforce_demo_config, load_config
from stacksprout.engine.api_keys import (
    generate_key,
    hash_key,
    key_can,
    looks_like_api_key,
    normalise_scopes,
    public_key_view,
)
from stacksprout.engine.demo_mode import DemoRateLimiter
from stacksprout.engine.usage import UsageRecorder
from stacksprout.features.registry import FEATURES
from stacksprout.security import SecretBox
from stacksprout.storage.adapters import InMemoryEventBus, RedisEventBus
from stacksprout.storage.cas import LocalCAS, create_cas
from stacksprout.storage.factory import create_storage

logger = logging.getLogger(__name__)


class StackSproutService:
    """High-level application facade shared by the REST API and background workers."""

    def __init__(self, cfg: StackSproutConfig | None = None) -> None:
        self.cfg = enforce_demo_config(cfg or load_config())
        self.storage = create_storage(self.cfg.storage)
        self.cas: LocalCAS = create_cas(self.cfg.storage)
        self.secret_box = SecretBox(key_path=self._resolve_master_key_path())
        self.rbac = RBACManager(
            self.storage,
            session_ttl_hours=self.cfg.auth.session_ttl_hours,
            allow_open_signup=self.cfg.auth.allow_open_signup,
            sso_required_plan=self.cfg.sso.required_plan,
        )
        self.demo_limiter = DemoRateLimiter()
        self.usage = UsageRecorder(self.storage, offline=self.cfg.demo.enabled)
        self.event_bus = (
            RedisEventBus(self.cfg.storage.redis_url, prefix=self.cfg.storage.redis_prefix)
            if self.cfg.storage.cache_backend == "redis"
            else InMemoryEventBus()
        )
        self._initialized = False

    def _resolve_master_key_path(self) -> Path:
        if self.cfg.storage.backend == "sqlite":
            return Path(self.cfg.storage.sqlite_path).parent / ".master.key"
        return Path(self.cfg.storage.cas_dir).parent / ".master.key"

    async def start(self) -> None:
        if self._initialized:
            return
        await self.storage.init()
        await self.rbac.backfill_home_workspaces()
        self._initialized = True

    async def stop(self) -> None:
        await self.storage.close()
        self._initialized = False

    # --- API keys --------------------------------------------------------
    async def authenticate_api_key(self, token: str) -> dict[str, Any] | None:
        if not token or not looks_like_api_key(token):
            return None
        key = await self.storage.get_api_key_by_hash(hash_key(token))
        if key is None or key.get("revoked_at"):
            return None
        await self.storage.touch_api_key(key["key_id"])
        return key

    def api_key_can(self, key: dict[str, Any], scope: str) -> bool:
        return key_can(key, scope)

    async def list_api_keys(self, tenant_id: str) -> list[dict[str, Any]]:
        return await self.storage.list_api_keys(tenant_id)

    async def create_api_key(
        self, *, name: str, scopes: list[str], tenant_id: str, created_by: str
    ) -> tuple[dict[str, Any], str]:
        """Create a key and return ``(public view, plaintext)``. Plaintext is never stored."""
        clean = normalise_scopes(scopes)
        plaintext, digest, prefix = generate_key()
        record = await self.storage.create_api_key(
            key_id=uuid.uuid4().hex,
            name=name,
            key_hash=digest,
            prefix=prefix,
            tenant_id=tenant_id,
            created_by=created_by,
            scopes=clean,
        )
        return public_key_view(record), plaintext

    async def revoke_api_key(self, key_id: str, tenant_id: str) -> bool:
        return await self.storage.revoke_api_key(key_id, tenant_id)

    # --- health ----------------------------------------------------------
    async def health(self) -> dict[str, Any]:
        return {
            "status": "ok",
            "version": __version__,
            "initialized": self._initialized,
            "storage": self.cfg.storage.backend,
            "cache": self.cfg.storage.cache_backend,
            "ai_enabled": self.cfg.models.llm.enabled,
            "features": [f.key for f in FEATURES if f.is_enabled(self.cfg)],
        }

    def infrastructure_status(self) -> list[dict[str, Any]]:
        return [
            {
                "id": "database",
                "name": "SQLite" if self.cfg.storage.backend == "sqlite" else "PostgreSQL",
                "active": True,
                "mode": self.cfg.storage.backend,
                "endpoint": self.cfg.storage.sqlite_path
                if self.cfg.storage.backend == "sqlite"
                else "postgres",
            },
            {
                "id": "cache",
                "name": "In-memory" if self.cfg.storage.cache_backend == "memory" else "Redis",
                "active": self.cfg.storage.cache_backend == "redis",
                "mode": self.cfg.storage.cache_backend,
                "endpoint": "",
            },
        ]

    # --- usage -----------------------------------------------------------
    async def usage_summary(
        self,
        tenant_id: str,
        *,
        days: int = 30,
        user_id: str = "",
        refresh_pricing: bool = False,
    ) -> dict[str, Any]:
        """`refresh_pricing` is accepted for API compatibility; this template does not
        fetch external price lists, so usage is reported in tokens only."""
        return await self.usage.summary(tenant_id, days=days, user_id=user_id)
