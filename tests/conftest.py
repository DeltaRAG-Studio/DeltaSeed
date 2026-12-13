"""Shared fixtures: an isolated SQLite-backed application per test."""

from __future__ import annotations

from collections.abc import AsyncIterator
from pathlib import Path

import httpx
import pytest

from stacksprout.config import StackSproutConfig
from stacksprout.interfaces.api import create_app


@pytest.fixture
def config(tmp_path: Path) -> StackSproutConfig:
    cfg = StackSproutConfig()
    cfg.storage.backend = "sqlite"
    cfg.storage.sqlite_path = str(tmp_path / "stacksprout.db")
    cfg.storage.cas_dir = str(tmp_path / "blobs")
    cfg.server.host = "127.0.0.1"
    cfg.server.serve_frontend_dist = False
    cfg.auth.allow_open_signup = True
    return cfg


@pytest.fixture
async def client(config: StackSproutConfig) -> AsyncIterator[httpx.AsyncClient]:
    app = create_app(config=config)
    async with app.router.lifespan_context(app):
        transport = httpx.ASGITransport(app=app)
        async with httpx.AsyncClient(transport=transport, base_url="http://testserver") as http:
            yield http


CREDENTIALS = {"email": "owner@example.com", "username": "owner", "password": "secret123"}


async def register_owner(client: httpx.AsyncClient) -> dict:
    res = await client.post(
        "/api/v1/auth/register",
        json={**CREDENTIALS, "accept_terms": True, "terms_version": "v1"},
    )
    assert res.status_code == 200, res.text
    return res.json()
