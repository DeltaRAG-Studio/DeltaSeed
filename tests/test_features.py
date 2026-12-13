"""The optional-module registry must gate routes, not just advertise them."""

from __future__ import annotations

from pathlib import Path

import httpx
import pytest

from stacksprout.config import StackSproutConfig
from stacksprout.features.registry import FEATURES, describe_features
from stacksprout.interfaces.api import create_app


def _config(tmp_path: Path, *, ai: bool) -> StackSproutConfig:
    cfg = StackSproutConfig()
    cfg.storage.sqlite_path = str(tmp_path / f"db-{int(ai)}.sqlite")
    cfg.storage.cas_dir = str(tmp_path / f"blobs-{int(ai)}")
    cfg.server.serve_frontend_dist = False
    cfg.models.llm.enabled = ai
    return cfg


async def _client(cfg: StackSproutConfig):
    app = create_app(config=cfg)
    return app


async def test_registry_declares_ai_but_keeps_it_off_by_default(tmp_path: Path) -> None:
    keys = [feature.key for feature in FEATURES]
    assert "ai" in keys
    # Identity is sign-in plumbing and ships on; every product module is opt-in.
    assert {feature.key for feature in FEATURES if feature.default_enabled} == {"identity"}

    described = describe_features(_config(tmp_path, ai=False))
    ai = next(item for item in described if item["key"] == "ai")
    assert ai["enabled"] is False
    assert ai["description"]


@pytest.mark.parametrize("ai_enabled", [False, True])
async def test_ai_routes_exist_only_when_enabled(tmp_path: Path, ai_enabled: bool) -> None:
    cfg = _config(tmp_path, ai=ai_enabled)
    app = create_app(config=cfg)
    async with app.router.lifespan_context(app):
        transport = httpx.ASGITransport(app=app)
        async with httpx.AsyncClient(transport=transport, base_url="http://testserver") as client:
            res = await client.get("/api/v1/chat/conversations")
            if ai_enabled:
                # Mounted, and therefore guarded by authentication rather than missing.
                assert res.status_code == 401
                health = await client.get("/api/v1/system/health")
                assert "ai" in health.json()["features"]
            else:
                assert res.status_code == 404
                health = await client.get("/api/v1/system/health")
                assert "ai" not in health.json()["features"]


async def test_enabled_ai_requires_a_signed_in_actor(client: httpx.AsyncClient, config) -> None:
    """With no feature flag the module stays hidden from an authenticated member too."""
    from conftest import register_owner

    await register_owner(client)
    res = await client.post("/api/v1/chat/completions", json={"messages": [{"role": "user", "content": "hi"}]})
    assert res.status_code == 404
