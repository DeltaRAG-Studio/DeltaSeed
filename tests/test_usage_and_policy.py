"""Usage aggregation shape and platform policy updates."""

from __future__ import annotations

import httpx
from conftest import register_owner


async def test_usage_summary_is_empty_but_well_formed(client: httpx.AsyncClient) -> None:
    await register_owner(client)
    res = await client.get("/api/v1/usage/summary?days=7")
    assert res.status_code == 200
    body = res.json()
    assert body["days"] == 7
    assert body["totals"]["total_tokens"] == 0
    assert body["by_source"] == [] and body["by_day"] == []


async def test_usage_events_are_aggregated(client: httpx.AsyncClient, config) -> None:
    await register_owner(client)
    svc = client._transport.app.state.service  # type: ignore[attr-defined]
    await svc.usage.record(
        source="test.api", provider="openai", model="gpt-4o-mini",
        prompt_tokens=120, output_tokens=30, tenant_id="default", user_id="usr_test",
    )
    await svc.usage.record(
        source="test.api", provider="openai", model="gpt-4o-mini",
        prompt_tokens=80, output_tokens=20, tenant_id="default", user_id="usr_test",
    )

    res = await client.get("/api/v1/usage/summary?days=7&scope=workspace")
    body = res.json()
    assert body["totals"]["total_tokens"] == 250
    assert body["totals"]["events"] == 2
    assert body["by_source"][0]["source"] == "test.api"
    assert body["by_model"][0]["model"] == "gpt-4o-mini"


async def test_platform_policy_update(client: httpx.AsyncClient) -> None:
    await register_owner(client)

    before = await client.get("/api/v1/system/policy")
    assert before.status_code == 200
    assert before.json()["allow_open_signup"] is True

    updated = await client.put(
        "/api/v1/system/policy",
        json={"allow_open_signup": False, "session_ttl_hours": 24},
    )
    assert updated.status_code == 200, updated.text
    assert updated.json()["allow_open_signup"] is False
    assert updated.json()["session_ttl_hours"] == 24

    after = await client.get("/api/v1/system/policy")
    assert after.json()["allow_open_signup"] is False


async def test_closed_signup_blocks_registration(client: httpx.AsyncClient) -> None:
    await register_owner(client)
    await client.put("/api/v1/system/policy", json={"allow_open_signup": False})
    await client.post("/api/v1/auth/logout")

    res = await client.post(
        "/api/v1/auth/register",
        json={
            "email": "second@example.com", "username": "second", "password": "secret123",
            "accept_terms": True, "terms_version": "v1",
        },
    )
    assert res.status_code in {400, 403}
