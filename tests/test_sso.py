"""Enterprise SSO: configuration, test-before-enable, binding, login and invitation join.

The identity provider is stubbed at the protocol boundary (``discover`` / ``exchange``);
everything else — flow storage, browser binding, PKCE state handling, session issuance
and RBAC enforcement — runs for real.
"""

from __future__ import annotations

import contextlib
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

import httpx
import pytest
from conftest import register_owner

from deltaseed.auth import SESSION_COOKIE_NAME
from deltaseed.config import DeltaSeedConfig
from deltaseed.features.sso import oidc

ISSUER = "https://idp.example.test"
# Loopback over plain HTTP is the documented local shape; it also lets the test
# client keep the Secure-less flow cookie, which a browser would refuse too.
BASE = "http://127.0.0.1:8000"
CALLBACK_PATH = "/api/v1/auth/sso/callback"
CALLBACK = f"{BASE}{CALLBACK_PATH}"


@pytest.fixture
def config(tmp_path: Path) -> DeltaSeedConfig:
    cfg = DeltaSeedConfig()
    cfg.storage.backend = "sqlite"
    cfg.storage.sqlite_path = str(tmp_path / "deltaseed.db")
    cfg.storage.cas_dir = str(tmp_path / "blobs")
    cfg.server.host = "127.0.0.1"
    cfg.server.serve_frontend_dist = False
    cfg.auth.allow_open_signup = True
    cfg.sso.enabled = True
    # Keep the plan gate out of the way here; its own test sets it explicitly.
    cfg.sso.required_plan = ""
    cfg.sso.public_base_url = BASE
    return cfg


@pytest.fixture
def idp(monkeypatch: pytest.MonkeyPatch) -> dict:
    """Stub the provider protocol and record what the app asked for."""
    state: dict = {"claims": {"sub": "subject-1", "email": "owner@example.com", "email_verified": True}}

    async def discover(issuer: str) -> oidc.Provider:
        assert issuer == ISSUER, issuer
        return oidc.Provider(
            issuer=issuer,
            authorize=f"{ISSUER}/authorize",
            token=f"{ISSUER}/token",
            jwks=f"{ISSUER}/jwks",
            token_auth="client_secret_basic",
        )

    async def exchange(provider, **kwargs) -> dict:
        state["exchange"] = {"provider": provider, **kwargs}
        return dict(state["claims"])

    monkeypatch.setattr("deltaseed.features.sso.router.oidc.discover", discover)
    monkeypatch.setattr("deltaseed.features.sso.router.oidc.exchange", exchange)
    return state


@contextlib.asynccontextmanager
async def _own_client(cfg: DeltaSeedConfig):
    """Build an app from a config that must be fixed before startup."""
    from deltaseed.interfaces.api import create_app

    app = create_app(config=cfg)
    async with app.router.lifespan_context(app):
        transport = httpx.ASGITransport(app=app)
        async with httpx.AsyncClient(transport=transport, base_url="http://testserver") as http:
            yield http


async def _tenant_id(client: httpx.AsyncClient) -> str:
    res = await client.get("/api/v1/auth/status")
    return res.json()["active_tenant"]["tenant_id"]


async def _configure(client: httpx.AsyncClient, tenant_id: str) -> dict:
    res = await client.put(
        f"/api/v1/tenants/{tenant_id}/sso",
        json={"revision": "", "issuer": ISSUER, "client_id": "client-abc", "client_secret": "s3cret"},
    )
    assert res.status_code == 200, res.text
    return res.json()


def _state_from(url: str) -> str:
    query = parse_qs(urlsplit(url).query)
    assert query["code_challenge_method"] == ["S256"]
    assert query["redirect_uri"] == [CALLBACK]
    return query["state"][0]


async def _callback(client: httpx.AsyncClient, url: str, **params) -> httpx.Response:
    return await client.get(
        CALLBACK_PATH,
        params={"state": _state_from(url), "code": "auth-code", **params},
        follow_redirects=False,
    )


async def _enable_sso(client: httpx.AsyncClient, tenant_id: str) -> dict:
    await _configure(client, tenant_id)
    tested = await client.post(f"/api/v1/tenants/{tenant_id}/sso/test")
    assert tested.status_code == 200, tested.text
    finished = await _callback(client, tested.json()["authorization_url"])
    assert finished.headers["location"] == "/settings?sso_tested=1"
    view = await client.get(f"/api/v1/tenants/{tenant_id}/sso")
    enabled = await client.post(
        f"/api/v1/tenants/{tenant_id}/sso/enabled",
        json={"revision": view.json()["revision"], "enabled": True},
    )
    assert enabled.status_code == 200, enabled.text
    return enabled.json()


async def test_settings_require_an_administrator_when_feature_is_on(
    client: httpx.AsyncClient, idp: dict
) -> None:
    await register_owner(client)
    tenant_id = await _tenant_id(client)
    await client.post("/api/v1/auth/logout")

    # Signed out.
    assert (await client.get(f"/api/v1/tenants/{tenant_id}/sso")).status_code in {401, 403}


async def test_save_requires_https_issuer_and_a_secret(
    client: httpx.AsyncClient, idp: dict
) -> None:
    await register_owner(client)
    tenant_id = await _tenant_id(client)

    plain = await client.put(
        f"/api/v1/tenants/{tenant_id}/sso",
        json={"revision": "", "issuer": "http://idp.example.test", "client_id": "c", "client_secret": "s"},
    )
    assert plain.status_code == 400
    assert "HTTPS" in plain.text

    no_secret = await client.put(
        f"/api/v1/tenants/{tenant_id}/sso",
        json={"revision": "", "issuer": ISSUER, "client_id": "c", "client_secret": ""},
    )
    assert no_secret.status_code == 400
    assert "client secret" in no_secret.text.lower()

    saved = await _configure(client, tenant_id)
    assert saved["issuer"] == ISSUER
    assert saved["has_secret"] is True
    assert saved["enabled"] is False
    assert saved["revision"]
    assert saved["callback_url"] == CALLBACK
    # Not enabled yet, so there is no sign-in URL to hand out.
    assert saved["login_url"] == ""


async def test_enabling_requires_a_successful_test_first(
    client: httpx.AsyncClient, idp: dict
) -> None:
    await register_owner(client)
    tenant_id = await _tenant_id(client)
    saved = await _configure(client, tenant_id)

    early = await client.post(
        f"/api/v1/tenants/{tenant_id}/sso/enabled",
        json={"revision": saved["revision"], "enabled": True},
    )
    assert early.status_code == 400
    assert "successful SSO test" in early.text

    started = await client.post(f"/api/v1/tenants/{tenant_id}/sso/test")
    assert started.status_code == 200, started.text
    assert started.json()["authorization_url"].startswith(f"{ISSUER}/authorize")

    finished = await _callback(client, started.json()["authorization_url"])
    assert finished.status_code == 303
    assert finished.headers["location"] == "/settings?sso_tested=1"

    view = await client.get(f"/api/v1/tenants/{tenant_id}/sso")
    assert view.json()["tested_at"]
    assert view.json()["enabled"] is False

    enabled = await client.post(
        f"/api/v1/tenants/{tenant_id}/sso/enabled",
        json={"revision": view.json()["revision"], "enabled": True},
    )
    assert enabled.status_code == 200
    assert enabled.json()["enabled"] is True
    assert enabled.json()["login_url"] == f"{BASE}/api/v1/auth/sso/{tenant_id}/start"


async def test_stale_revision_is_rejected(client: httpx.AsyncClient, idp: dict) -> None:
    await register_owner(client)
    tenant_id = await _tenant_id(client)
    first = await _configure(client, tenant_id)

    # A second save moves the revision on; replaying the old one must not silently win.
    second = await client.put(
        f"/api/v1/tenants/{tenant_id}/sso",
        json={"revision": first["revision"], "issuer": ISSUER, "client_id": "client-2", "client_secret": "s3cret"},
    )
    assert second.status_code == 200
    assert second.json()["revision"] != first["revision"]

    stale = await client.put(
        f"/api/v1/tenants/{tenant_id}/sso",
        json={"revision": first["revision"], "issuer": ISSUER, "client_id": "client-3", "client_secret": "s3cret"},
    )
    assert stale.status_code == 409


async def test_bind_then_sign_in_issues_a_workspace_scoped_session_that_can_be_revoked(
    client: httpx.AsyncClient, idp: dict
) -> None:
    await register_owner(client)
    local_headers = {"Authorization": f"Bearer {client.cookies[SESSION_COOKIE_NAME]}"}
    tenant_id = await _tenant_id(client)
    enabled = await _enable_sso(client, tenant_id)

    bound = await client.post(f"/api/v1/tenants/{tenant_id}/sso/bind")
    assert bound.status_code == 200, bound.text
    link = await _callback(client, bound.json()["authorization_url"])
    assert link.headers["location"] == "/settings?linked=enterprise-sso"

    view = await client.get(f"/api/v1/tenants/{tenant_id}/sso")
    assert view.json()["linked"] is True

    started = await client.get(f"/api/v1/auth/sso/{tenant_id}/start", follow_redirects=False)
    assert started.status_code == 303
    assert started.headers["location"].startswith(f"{ISSUER}/authorize")

    signed_in = await _callback(client, started.headers["location"])
    assert signed_in.status_code == 303
    assert signed_in.headers["location"] == "/overview"

    status = (await client.get("/api/v1/auth/status")).json()
    assert status["current_user"]["sso_workspace_id"] == tenant_id
    assert status["initialized"] is True

    disabled = await client.post(
        f"/api/v1/tenants/{tenant_id}/sso/enabled",
        json={"revision": enabled["revision"], "enabled": False},
        headers=local_headers,
    )
    assert disabled.status_code == 200, disabled.text
    assert (await client.get("/api/v1/auth/status")).json()["current_user"] is None
    local = (await client.get("/api/v1/auth/status", headers=local_headers)).json()
    assert local["current_user"]["role"] == "admin"


async def test_unknown_workspace_slug_does_not_start_a_flow(
    client: httpx.AsyncClient, idp: dict
) -> None:
    await register_owner(client)
    res = await client.get("/api/v1/auth/sso/no-such-workspace/start", follow_redirects=False)
    assert res.status_code == 303
    assert res.headers["location"].startswith("/login?oauth_error=")


async def test_invitation_bound_first_sign_in_creates_the_member(
    client: httpx.AsyncClient, idp: dict
) -> None:
    await register_owner(client)
    tenant_id = await _tenant_id(client)
    await _enable_sso(client, tenant_id)

    invited = await client.post(
        f"/api/v1/tenants/{tenant_id}/invitations",
        json={"email": "newcomer@example.com", "username": "newcomer", "role": "member"},
    )
    assert invited.status_code == 200, invited.text
    token = invited.json()["token"]

    # The IdP vouches for a different address than the invitation: no account is created.
    idp["claims"] = {"sub": "subject-2", "email": "someone@example.com", "email_verified": True}
    started = await client.get(
        "/api/v1/auth/sso/invitation/start", params={"invite": token}, follow_redirects=False
    )
    assert started.status_code == 303
    mismatch = await _callback(client, started.headers["location"])
    assert mismatch.headers["location"].startswith("/login?oauth_error=")

    idp["claims"] = {"sub": "subject-2", "email": "newcomer@example.com", "email_verified": True}
    started = await client.get(
        "/api/v1/auth/sso/invitation/start", params={"invite": token}, follow_redirects=False
    )
    accepted = await _callback(client, started.headers["location"])
    assert accepted.status_code == 303
    assert accepted.headers["location"] == "/overview"

    status = (await client.get("/api/v1/auth/status")).json()
    assert status["current_user"]["email"] == "newcomer@example.com"
    assert status["current_user"]["effective_role"] == "member"
    assert status["current_user"]["sso_workspace_id"] == tenant_id


async def test_revoked_invitation_cannot_finish_an_in_progress_sso_sign_in(
    client: httpx.AsyncClient, idp: dict,
) -> None:
    await register_owner(client)
    tenant_id = await _tenant_id(client)
    await _enable_sso(client, tenant_id)
    path = f"/api/v1/tenants/{tenant_id}/invitations"
    invited = await client.post(path, json={"email": "newcomer@example.com", "role": "member"})
    assert invited.status_code == 200, invited.text
    invite = invited.json()

    started = await client.get("/api/v1/auth/sso/invitation/start", params={"invite": invite["token"]})
    assert started.status_code == 303
    assert started.headers["location"].startswith(f"{ISSUER}/authorize")
    revoked = await client.delete(f"{path}/{invite['invite_id']}")
    assert revoked.status_code == 200, revoked.text

    idp["claims"] = {"sub": "subject-2", "email": "newcomer@example.com", "email_verified": True}
    callback = await _callback(client, started.headers["location"])
    assert callback.headers["location"].startswith("/login?oauth_error=")
    assert not any(
        cookie.startswith(f"{SESSION_COOKIE_NAME}=")
        for cookie in callback.headers.get_list("set-cookie")
    )
    status = (await client.get("/api/v1/auth/status")).json()
    assert status["current_user"]["email"] == "owner@example.com"


async def test_plan_gate_blocks_workspaces_on_another_plan(
    config: DeltaSeedConfig, idp: dict
) -> None:
    config.sso.required_plan = "enterprise"
    async with _own_client(config) as client:
        await register_owner(client)
        tenant_id = await _tenant_id(client)
        res = await client.get(f"/api/v1/tenants/{tenant_id}/sso")
        assert res.status_code == 404
        assert "enterprise" in res.text


async def test_flow_cookie_is_required_for_the_callback(
    client: httpx.AsyncClient, idp: dict
) -> None:
    await register_owner(client)
    tenant_id = await _tenant_id(client)
    await _configure(client, tenant_id)
    started = await client.post(f"/api/v1/tenants/{tenant_id}/sso/test")

    client.cookies.clear()  # lose the browser binding
    res = await _callback(client, started.json()["authorization_url"])
    assert res.headers["location"].startswith("/login?oauth_error=")


async def test_disabled_feature_leaves_no_routes(config: DeltaSeedConfig) -> None:
    config.sso.enabled = False
    async with _own_client(config) as client:
        await register_owner(client)
        tenant_id = await _tenant_id(client)
        assert (await client.get(f"/api/v1/tenants/{tenant_id}/sso")).status_code == 404
        assert (await client.get(f"/api/v1/auth/sso/{tenant_id}/start")).status_code == 404


@pytest.mark.parametrize(
    "issuer",
    [
        "http://idp.example.test",
        "https://user:pw@idp.example.test",
        "https://idp.example.test?x=1",
        "not-a-url",
    ],
)
def test_issuer_validation_rejects_anything_but_a_bare_https_origin(issuer: str) -> None:
    with pytest.raises(oidc.OIDCError):
        oidc.validate_issuer(issuer)
