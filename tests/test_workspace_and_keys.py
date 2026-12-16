"""Workspace creation, membership and scoped API keys."""

from __future__ import annotations

import httpx
from conftest import register_owner


async def test_create_workspace_and_list(client: httpx.AsyncClient) -> None:
    await register_owner(client)

    res = await client.post("/api/v1/tenants", json={"name": "Acme", "plan": "team"})
    assert res.status_code == 200, res.text
    tenant = res.json()
    assert tenant["name"] == "Acme"
    assert tenant["plan"] == "team"

    listed = await client.get("/api/v1/tenants")
    names = [item["name"] for item in listed.json()]
    assert "Acme" in names


async def test_api_key_lifecycle_and_scope_enforcement(client: httpx.AsyncClient) -> None:
    await register_owner(client)
    tenant_id = (await client.get("/api/v1/auth/status")).json()["active_tenant"]["tenant_id"]

    scopes = await client.get(f"/api/v1/workspaces/{tenant_id}/api-keys/scopes")
    assert scopes.status_code == 200
    available = {item["scope"] for item in scopes.json()}
    assert "usage:read" in available

    created = await client.post(
        f"/api/v1/workspaces/{tenant_id}/api-keys",
        json={"name": "ci", "scopes": ["usage:read"]},
    )
    assert created.status_code == 200, created.text
    payload = created.json()
    plaintext = payload["plaintext"]
    assert plaintext.startswith("ds_")
    assert payload["key"]["scopes"] == ["usage:read"]

    # The key authenticates without a session cookie.
    headered = await client.get(
        "/api/v1/usage/summary", headers={"Authorization": f"Bearer {plaintext}"}
    )
    assert headered.status_code == 200, headered.text

    # A key lacking the scope is refused.
    denied = await client.get(
        "/api/v1/api-keys", headers={"Authorization": f"Bearer {plaintext}"}
    )
    assert denied.status_code in {401, 403}

    revoked = await client.delete(f"/api/v1/workspaces/{tenant_id}/api-keys/{payload['key']['key_id']}")
    assert revoked.status_code == 200

    after = await client.get(
        "/api/v1/usage/summary", headers={"Authorization": f"Bearer {plaintext}"}
    )
    assert after.status_code == 401


async def test_revoked_key_cannot_be_used_twice(client: httpx.AsyncClient) -> None:
    await register_owner(client)
    tenant_id = (await client.get("/api/v1/auth/status")).json()["active_tenant"]["tenant_id"]
    created = await client.post(
        f"/api/v1/workspaces/{tenant_id}/api-keys",
        json={"name": "tmp", "scopes": ["usage:read"]},
    )
    key_id = created.json()["key"]["key_id"]
    plaintext = created.json()["plaintext"]

    await client.delete(f"/api/v1/workspaces/{tenant_id}/api-keys/{key_id}")
    again = await client.delete(f"/api/v1/workspaces/{tenant_id}/api-keys/{key_id}")
    assert again.status_code == 404

    res = await client.get(
        "/api/v1/usage/summary", headers={"Authorization": f"Bearer {plaintext}"}
    )
    assert res.status_code == 401
