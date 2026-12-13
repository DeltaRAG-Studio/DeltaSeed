"""Health, infrastructure and identity endpoints."""

from __future__ import annotations

import httpx


async def test_health_reports_backend_and_version(client: httpx.AsyncClient) -> None:
    res = await client.get("/api/v1/system/health")
    assert res.status_code == 200
    body = res.json()
    assert body["status"] == "ok"
    assert body["storage"] == "sqlite"
    assert body["ai_enabled"] is False
    assert body["version"]


async def test_infrastructure_requires_platform_admin(client: httpx.AsyncClient) -> None:
    res = await client.get("/api/v1/system/infrastructure")
    # Loopback + no accounts yet keeps the zero-config impression for setup calls,
    # but this endpoint still demands a platform credential.
    assert res.status_code in {401, 403}


async def test_api_404_is_not_swallowed_by_the_spa(client: httpx.AsyncClient) -> None:
    res = await client.get("/api/v1/does-not-exist", headers={"accept": "text/html"})
    assert res.status_code == 404
    assert res.headers["content-type"].startswith("application/json")
