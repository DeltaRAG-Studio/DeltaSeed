"""Exercise the example through the same session and key paths as a client."""

from __future__ import annotations

from collections.abc import AsyncIterator
from pathlib import Path

import httpx
import pytest
from conftest import register_owner

from deltaseed.config import DeltaSeedConfig, load_config
from deltaseed.interfaces.api import create_app


@pytest.fixture
async def agent_client(config: DeltaSeedConfig) -> AsyncIterator[httpx.AsyncClient]:
    config.agent_example_enabled = True
    app = create_app(config=config)
    async with app.router.lifespan_context(app), httpx.AsyncClient(
        transport=httpx.ASGITransport(app=app), base_url="http://testserver",
    ) as client:
        yield client


async def test_agent_example_is_opt_in(
    client: httpx.AsyncClient, monkeypatch: pytest.MonkeyPatch, tmp_path: Path,
) -> None:
    path = "/api/v1/workspaces/default/agent-example/text-stats"
    assert (await client.post(path, json={"text": "hello"})).status_code == 404
    assert "agent_example" not in (await client.get("/api/v1/system/health")).json()["features"]
    await register_owner(client)
    scopes = await client.get("/api/v1/api-keys/scopes")
    assert scopes.status_code == 200
    assert "agent:example" not in {item["scope"] for item in scopes.json()}

    config_path = tmp_path / "deltaseed.yaml"
    monkeypatch.setenv("DELTASEED_AGENT_EXAMPLE_ENABLED", "1")
    assert load_config(config_path).agent_example_enabled is True
    monkeypatch.setenv("DELTASEED_DEMO_MODE", "1")
    assert load_config(config_path).agent_example_enabled is False


async def test_agent_example_meters_calls_only_in_the_authorized_workspace(
    agent_client: httpx.AsyncClient,
) -> None:
    client = agent_client
    health = await client.get("/api/v1/system/health")
    assert "agent_example" in health.json()["features"]
    missing_auth = await client.post(
        "/api/v1/workspaces/default/agent-example/text-stats", json={"text": "hello"},
    )
    assert missing_auth.status_code == 401

    await register_owner(client)
    status = (await client.get("/api/v1/auth/status")).json()
    workspace_id = status["active_tenant"]["tenant_id"]
    path = f"/api/v1/workspaces/{workspace_id}/agent-example/text-stats"
    usage_path = "/api/v1/usage/summary?scope=workspace"
    payload = {"text": "hi\n世界"}
    result = await client.post(path, json=payload)
    assert result.status_code == 200 and result.json() == {"characters": 5, "lines": 2}
    assert (await client.post(path, json={"text": "x" * 8001})).status_code == 422

    key_path = f"/api/v1/workspaces/{workspace_id}/api-keys"
    example_key = await client.post(key_path, json={"name": "Text", "scopes": ["agent:example"]})
    assert example_key.status_code == 200, example_key.text
    headers = {"Authorization": f"Bearer {example_key.json()['plaintext']}"}
    usage_key = await client.post(key_path, json={"name": "Usage", "scopes": ["usage:read"]})
    usage_headers = {"Authorization": f"Bearer {usage_key.json()['plaintext']}"}
    assert (await client.post(path, json=payload, headers=usage_headers)).status_code == 403
    assert (await client.get(usage_path, headers=headers)).status_code == 403

    other = await client.post("/api/v1/tenants", json={"name": "Other workspace"})
    assert other.status_code == 200, other.text
    other_id = other.json()["tenant_id"]
    other_path = f"/api/v1/workspaces/{other_id}/agent-example/text-stats"
    assert (await client.post(other_path, json=payload, headers=headers)).status_code == 403
    assert (await client.post(path, json=payload, headers=headers)).status_code == 200

    totals = (await client.get(usage_path)).json()["totals"]
    assert totals == {"events": 2, "prompt_tokens": 0, "output_tokens": 0, "total_tokens": 0}
    assert (await client.post("/api/v1/auth/switch-tenant", json={"tenant_id": other_id})).is_success
    assert (await client.get(usage_path)).json()["totals"]["events"] == 0
    assert (await client.post(path, json=payload)).status_code == 403
