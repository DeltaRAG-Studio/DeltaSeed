"""Sign-in extras: providers, email verification, password reset, passkeys, terms."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path
from typing import Any
from unittest.mock import AsyncMock

import httpx
import pytest
from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.asymmetric import ec, padding, rsa
from fastapi.testclient import TestClient

from stacksprout.config import StackSproutConfig
from stacksprout.interfaces.api import create_app
from stacksprout.oauth_terms import TERMS_VERSION
from stacksprout.service import StackSproutService
from stacksprout.webauthn import _cbor_encode, b64url_encode, cose_es256, rp_id_hash

BASE = "/api/v1/auth/passkeys"
CREDENTIAL = b"local-test-credential"
ACCOUNT = {
    "email": "passkey@example.test",
    "username": "Tester",
    "password": "password123",
    "accept_terms": True,
    "terms_version": TERMS_VERSION,
}


def _config(tmp_path: Path, *, public_base_url: str = "") -> StackSproutConfig:
    cfg = StackSproutConfig()
    cfg.storage.sqlite_path = str(tmp_path / "identity.db")
    cfg.storage.cas_dir = str(tmp_path / "blobs")
    cfg.server.host = "127.0.0.1"
    cfg.server.serve_frontend_dist = False
    cfg.sso.public_base_url = public_base_url
    return cfg


@pytest.fixture
def studio(tmp_path: Path):
    cfg = _config(tmp_path)
    with TestClient(
        create_app(StackSproutService(cfg)), base_url="http://localhost", client=("10.0.0.9", 60000)
    ) as client:
        assert client.post("/api/v1/auth/register", json=ACCOUNT).is_success
        yield client


def _client_data(ceremony: str, options: dict[str, Any], origin: str) -> bytes:
    return json.dumps(
        {"type": f"webauthn.{ceremony}", "challenge": options["challenge"], "origin": origin},
    ).encode()


def _registration_payload(options, origin, cose_key, *, extensions=False):
    flags = 0x41 | (0x80 if extensions else 0)
    raw = (
        rp_id_hash(options["rp"]["id"])
        + bytes([flags])
        + b"\0" * 20
        + len(CREDENTIAL).to_bytes(2, "big")
        + CREDENTIAL
        + cose_key
    )
    if extensions:
        raw += _cbor_encode({"credProtect": 2})
    return {
        "id": b64url_encode(CREDENTIAL),
        "response": {
            "clientDataJSON": b64url_encode(_client_data("create", options, origin)),
            "attestationObject": b64url_encode(
                _cbor_encode({"fmt": "none", "authData": raw, "authStmt": {}})
            ),
        },
    }


# --- providers, configuration and password reset ---------------------------


def test_providers_report_only_what_is_configured(studio: TestClient) -> None:
    providers = studio.get("/api/v1/auth/providers").json()
    assert providers == {
        "github": False,
        "google": False,
        "passkey": True,
        "email_verification": False,
        "password_reset": False,
        "custom": [],
    }


def test_identity_config_is_administrator_only(studio: TestClient) -> None:
    assert studio.get("/api/v1/identity/config").status_code == 200
    studio.cookies.clear()
    assert studio.get("/api/v1/identity/config").status_code == 401


def test_identity_config_round_trip_matches_the_settings_form(studio: TestClient) -> None:
    """The settings tab sends exactly this shape; the API has to accept and apply it."""
    payload = {
        "public_base_url": "https://app.example.com",
        "oauth": {
            "github": {"enabled": True, "client_id": "gh-id", "client_secret": "gh-secret"},
            # An untouched secret is omitted rather than sent empty.
            "google": {"enabled": False, "client_id": ""},
            "custom": [
                {
                    "name": "Acme OIDC",
                    "enabled": False,
                    "client_id": "acme-id",
                    "authorize_url": "https://idp.example.com/authorize",
                    "token_url": "https://idp.example.com/token",
                    "userinfo_url": "https://idp.example.com/userinfo",
                    "issuer": "https://idp.example.com",
                    "jwks_url": "https://idp.example.com/jwks",
                    "token_auth_method": "client_secret_post",
                    "scopes": "openid email profile",
                    "icon_url": "",
                }
            ],
        },
        "smtp": {
            "enabled": True,
            "host": "smtp.example.com",
            "port": 587,
            "username": "mailer",
            "password": "hunter2",
            "from_address": "noreply@example.com",
            "from_name": "StackSprout",
            "security": "starttls",
            "require_verification": True,
            "allow_password_reset": True,
        },
    }
    res = studio.put("/api/v1/identity/config", json=payload)
    assert res.status_code == 200, res.text
    saved = res.json()

    assert saved["public_base_url"] == "https://app.example.com"
    assert saved["oauth"]["github"]["enabled"] is True
    assert saved["oauth"]["github"]["has_secret"] is True
    assert saved["oauth"]["google"]["has_secret"] is False
    assert [row["name"] for row in saved["oauth"]["custom"]] == ["Acme OIDC"]
    assert saved["smtp"]["host"] == "smtp.example.com"
    assert saved["smtp"]["has_password"] is True
    assert saved["smtp"]["require_verification"] is True

    providers = studio.get("/api/v1/auth/providers").json()
    assert providers["github"] is True
    assert providers["google"] is False
    assert providers["email_verification"] is True
    assert providers["password_reset"] is True
    # The custom provider is saved but still switched off, so it stays off the sign-in screen.
    assert providers["custom"] == []

    # Saving again without a secret keeps the stored one, which is what the form does.
    again = studio.put(
        "/api/v1/identity/config",
        json={"oauth": {"github": {"enabled": True, "client_id": "gh-id"}}},
    )
    assert again.status_code == 200, again.text
    assert again.json()["oauth"]["github"]["has_secret"] is True


def test_password_reset_is_unavailable_until_smtp_allows_it(studio: TestClient) -> None:
    res = studio.post("/api/v1/auth/password-reset/send", json={"account": ACCOUNT["email"]})
    assert res.status_code == 404
    assert studio.post(
        "/api/v1/auth/password-reset/confirm",
        json={"account": ACCOUNT["email"], "code": "123456", "new_password": "newsecret"},
    ).status_code == 404


# --- email verification ----------------------------------------------------


async def test_verification_link_signs_the_account_in(tmp_path: Path) -> None:
    cfg = _config(tmp_path)
    app = create_app(config=cfg)
    async with app.router.lifespan_context(app):
        transport = httpx.ASGITransport(app=app)
        async with httpx.AsyncClient(transport=transport, base_url="http://testserver") as http:
            owner = await http.post(
                "/api/v1/auth/register",
                json={"email": "owner@example.com", "username": "owner", "password": "secret123"},
            )
            assert owner.status_code == 200, owner.text
            second = await http.post(
                "/api/v1/auth/register",
                json={
                    "email": "second@example.com",
                    "username": "second",
                    "password": "secret123",
                    "accept_terms": True,
                    "terms_version": "v1",
                },
            )
            assert second.status_code == 200, second.text
            assert second.json()["user"]["email_verified"] is False

            raw = await app.state.service.rbac.issue_email_verification(
                second.json()["user"]["user_id"]
            )
            stale = await http.post("/api/v1/auth/verify-email", json={"token": "not-a-real-token"})
            assert stale.status_code == 400

            verified = await http.post("/api/v1/auth/verify-email", json={"token": raw})
            assert verified.status_code == 200, verified.text
            assert verified.json()["user"]["email_verified"] is True
            assert verified.json()["token"]
            # The link signs the account in, so the session cookie is now set.
            status = await http.get("/api/v1/auth/status")
            assert status.json()["current_user"]["email"] == "second@example.com"


async def test_registration_fails_closed_when_verification_cannot_be_completed(
    tmp_path: Path,
) -> None:
    """Verification on, identity module off: no account may be created unverifiable."""
    from stacksprout.identity import IDENTITY_CONFIG_KEY, load_identity

    cfg = _config(tmp_path)
    cfg.identity.enabled = False
    app = create_app(config=cfg)
    async with app.router.lifespan_context(app):
        svc = app.state.service
        config = await load_identity(svc.storage)
        config["smtp"]["enabled"] = True
        config["smtp"]["require_verification"] = True
        await svc.storage.put_setting(IDENTITY_CONFIG_KEY, config)

        transport = httpx.ASGITransport(app=app)
        async with httpx.AsyncClient(transport=transport, base_url="http://testserver") as http:
            res = await http.post(
                "/api/v1/auth/register",
                json={
                    "email": "owner@example.com",
                    "username": "owner",
                    "password": "secret123",
                    "accept_terms": True,
                    "terms_version": "v1",
                },
            )
            assert res.status_code == 503, res.text
            assert "STACKSPROUT_IDENTITY_ENABLED" in res.json()["detail"]


# --- passkeys --------------------------------------------------------------


@pytest.mark.parametrize(
    ("key_type", "public_base_url", "origin", "rp_id", "extensions"),
    [
        ("ES256", "", "http://localhost", "localhost", False),
        ("RS256", "", "http://localhost", "localhost", True),
        ("ES256", "https://passkeys.example.test", "https://passkeys.example.test", "passkeys.example.test", True),
    ],
)
def test_passkey_registration_and_login(
    tmp_path: Path, key_type: str, public_base_url: str, origin: str, rp_id: str, extensions: bool
) -> None:
    cfg = _config(tmp_path, public_base_url=public_base_url)
    with TestClient(
        create_app(StackSproutService(cfg)), base_url="http://localhost", client=("10.0.0.9", 60000)
    ) as client:
        assert client.post("/api/v1/auth/register", json=ACCOUNT).is_success
        if key_type == "ES256":
            private = ec.generate_private_key(ec.SECP256R1())
            numbers = private.public_key().public_numbers()
            cose_key = cose_es256(numbers.x.to_bytes(32, "big"), numbers.y.to_bytes(32, "big"))
        else:
            private = rsa.generate_private_key(public_exponent=65537, key_size=2048)
            numbers = private.public_key().public_numbers()
            cose_key = _cbor_encode(
                {1: 3, 3: -257, -1: numbers.n.to_bytes(256, "big"), -2: b"\x01\x00\x01"}
            )

        options = client.post(BASE + "/register/options").json()
        assert options["rp"]["id"] == rp_id
        registered = client.post(
            BASE + "/register/verify",
            json=_registration_payload(options, origin, cose_key, extensions=extensions),
        )
        assert registered.status_code == 200, registered.text
        assert registered.json()["user"]["passkeys"][0]["credential_id"] == b64url_encode(CREDENTIAL)

        client.cookies.clear()
        login = client.post(BASE + "/login/options").json()
        assert login["rpId"] == rp_id
        client_raw = _client_data("get", login, origin)
        authenticator = rp_id_hash(rp_id) + b"\x01" + (1).to_bytes(4, "big")
        signed = authenticator + hashlib.sha256(client_raw).digest()
        if isinstance(private, ec.EllipticCurvePrivateKey):
            signature = private.sign(signed, ec.ECDSA(hashes.SHA256()))
        else:
            signature = private.sign(signed, padding.PKCS1v15(), hashes.SHA256())
        verified = client.post(
            BASE + "/login/verify",
            json={
                "id": b64url_encode(CREDENTIAL),
                "response": {
                    "clientDataJSON": b64url_encode(client_raw),
                    "authenticatorData": b64url_encode(authenticator),
                    "signature": b64url_encode(signature),
                },
            },
        )
        assert verified.status_code == 200, verified.text
        assert verified.json()["user"]["email"] == ACCOUNT["email"]
        assert client.get("/api/v1/auth/status").json()["current_user"]["email"] == ACCOUNT["email"]


@pytest.mark.parametrize("action", ["login", "register"])
def test_passkey_malformed_payloads_return_bad_request(studio: TestClient, action: str) -> None:
    verifier = BASE + f"/{action}/verify"
    for payload in (
        {"response": []},
        {"id": b64url_encode(CREDENTIAL), "response": {"clientDataJSON": "!invalid"}},
        {"id": b64url_encode(CREDENTIAL), "response": {"clientDataJSON": b64url_encode(b"[]")}},
    ):
        assert studio.post(verifier, json=payload).status_code == 400
    assert (
        studio.post(verifier, content="{", headers={"Content-Type": "application/json"}).status_code
        == 400
    )


@pytest.mark.parametrize("cose_key", [_cbor_encode({1: 1, 3: -8}), _cbor_encode([]), b"\xbf"])
def test_passkey_registration_rejects_invalid_or_unsupported_cose_key(
    studio: TestClient, cose_key: bytes
) -> None:
    options = studio.post(BASE + "/register/options").json()
    verified = studio.post(
        BASE + "/register/verify",
        json=_registration_payload(options, "http://localhost", cose_key),
    )
    assert verified.status_code == 400
    assert not studio.get("/api/v1/auth/status").json()["current_user"]["passkeys"]


# --- terms gate for OAuth-created accounts ---------------------------------


def _configure_github(client: TestClient, *, email: str) -> dict:
    registration = client.post(
        "/api/v1/auth/register",
        json={"email": email, "username": "Owner", "password": "password123"},
    )
    assert registration.is_success, registration.text
    config = client.put(
        "/api/v1/identity/config",
        json={"oauth": {"github": {"enabled": True, "client_id": "test", "client_secret": "test"}}},
    )
    assert config.is_success, config.text
    assert client.post("/api/v1/auth/logout").is_success
    return registration.json()["user"]


def _oauth_login(client: TestClient) -> None:
    start = client.get("/api/v1/auth/oauth/github/start", params={"mode": "login"}, follow_redirects=False)
    assert start.status_code == 302
    from urllib.parse import parse_qs, urlparse

    state = parse_qs(urlparse(start.headers["location"]).query)["state"][0]
    callback = client.get(
        "/api/v1/auth/oauth/github/callback",
        params={"code": "from-provider", "state": state},
        follow_redirects=False,
    )
    assert callback.status_code == 302, callback.text
    assert callback.headers["location"] == "/overview"


def test_new_oauth_account_must_accept_terms_before_using_the_api(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(
        "stacksprout.features.identity.router.exchange_oauth",
        AsyncMock(
            return_value={"subject": "github-new", "email": "new@example.test", "username": "New"}
        ),
    )
    cfg = _config(tmp_path)
    with TestClient(create_app(StackSproutService(cfg)), base_url="http://localhost") as client:
        _configure_github(client, email="owner@example.test")
        terms = {"accept_terms": True, "terms_version": TERMS_VERSION}
        assert client.post("/api/v1/auth/terms", json=terms).status_code == 401
        _oauth_login(client)
        pending = client.get("/api/v1/auth/status").json()["current_user"]
        assert pending["required_terms_version"] == TERMS_VERSION

        blocked = client.get("/api/v1/tenants")
        assert blocked.status_code == 403
        assert blocked.json()["detail"]["code"] == "terms_required"
        assert client.post("/api/v1/auth/terms", json={**terms, "accept_terms": False}).status_code == 422
        assert client.post("/api/v1/auth/terms", json={**terms, "terms_version": "old"}).status_code == 409
        assert client.post("/api/v1/auth/logout").is_success

        _oauth_login(client)
        assert client.post("/api/v1/auth/terms", json=terms).is_success
        user = client.get("/api/v1/auth/status").json()["current_user"]
        assert user["required_terms_version"] is None
        assert user["terms_version"] == TERMS_VERSION
        assert client.get("/api/v1/tenants").is_success


# --- the module can be switched off ----------------------------------------


async def test_identity_routes_are_absent_when_the_module_is_off(tmp_path: Path) -> None:
    cfg = _config(tmp_path)
    cfg.identity.enabled = False
    app = create_app(config=cfg)
    async with app.router.lifespan_context(app):
        transport = httpx.ASGITransport(app=app)
        async with httpx.AsyncClient(transport=transport, base_url="http://testserver") as http:
            assert (await http.get("/api/v1/auth/providers")).status_code == 404
            assert (await http.post("/api/v1/auth/passkeys/login/options")).status_code == 404
            health = await http.get("/api/v1/system/health")
            assert "identity" not in health.json()["features"]
