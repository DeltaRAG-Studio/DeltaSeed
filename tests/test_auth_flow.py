"""Registration, session, tenancy switching and permission boundaries."""

from __future__ import annotations

import httpx
from conftest import CREDENTIALS, register_owner


async def test_first_account_becomes_platform_admin(client: httpx.AsyncClient) -> None:
    status = await client.get("/api/v1/auth/status")
    assert status.json()["initialized"] is False

    body = await register_owner(client)
    user = body["user"]
    assert user["role"] == "admin"
    assert user["email"] == CREDENTIALS["email"]

    status = await client.get("/api/v1/auth/status")
    payload = status.json()
    assert payload["initialized"] is True
    assert payload["current_user"]["username"] == CREDENTIALS["username"]
    assert payload["active_tenant"]["tenant_id"]


async def test_duplicate_email_is_rejected(client: httpx.AsyncClient) -> None:
    await register_owner(client)
    res = await client.post(
        "/api/v1/auth/register",
        json={**CREDENTIALS, "accept_terms": True, "terms_version": "v1"},
    )
    assert res.status_code == 400


async def test_login_logout_round_trip(client: httpx.AsyncClient) -> None:
    await register_owner(client)
    await client.post("/api/v1/auth/logout")

    bad = await client.post(
        "/api/v1/auth/login", json={"email": CREDENTIALS["email"], "password": "wrong-pass"}
    )
    assert bad.status_code in {401, 429}

    ok = await client.post(
        "/api/v1/auth/login",
        json={"email": CREDENTIALS["email"], "password": CREDENTIALS["password"]},
    )
    assert ok.status_code == 200
    assert ok.json()["user"]["email"] == CREDENTIALS["email"]


async def test_session_required_for_protected_routes(client: httpx.AsyncClient) -> None:
    await register_owner(client)
    await client.post("/api/v1/auth/logout")
    res = await client.get("/api/v1/tenants")
    assert res.status_code == 401
