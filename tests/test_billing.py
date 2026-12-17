"""Stripe billing: checkout, portal, the signed webhook and the plan a subscription grants.

Stripe itself is stubbed at the HTTP boundary (``create_checkout_session`` /
``create_portal_session``). Signature verification, event attribution, idempotency,
cross-workspace isolation and every plan change run for real.
"""

from __future__ import annotations

import contextlib
import hashlib
import hmac
import json
import time
from collections.abc import AsyncIterator
from pathlib import Path
from typing import Any

import httpx
import pytest
from conftest import register_owner

from deltaseed.config import DeltaSeedConfig
from deltaseed.interfaces.api import create_app

BASE = "http://127.0.0.1:8000"
WEBHOOK_PATH = "/api/v1/billing/webhook"
SECRET_KEY = "sk_test_123"
WEBHOOK_SECRET = "whsec_test_123"
PRICES = {"team": "price_team_123", "enterprise": "price_ent_456"}
CHECKOUT_URL = "https://checkout.stripe.com/c/pay/cs_test_123"
PORTAL_URL = "https://billing.stripe.com/p/session/test_123"


@pytest.fixture
def config(tmp_path: Path) -> DeltaSeedConfig:
    cfg = DeltaSeedConfig()
    cfg.storage.backend = "sqlite"
    cfg.storage.sqlite_path = str(tmp_path / "deltaseed.db")
    cfg.storage.cas_dir = str(tmp_path / "blobs")
    cfg.server.host = "127.0.0.1"
    cfg.server.serve_frontend_dist = False
    cfg.auth.allow_open_signup = True
    # Checkout and portal return URLs need a canonical origin, exactly as for SSO.
    cfg.sso.public_base_url = BASE
    cfg.billing.enabled = True
    cfg.billing.secret_key = SECRET_KEY
    cfg.billing.webhook_secret = WEBHOOK_SECRET
    cfg.billing.price_ids = dict(PRICES)
    return cfg


@pytest.fixture
def stripe(monkeypatch: pytest.MonkeyPatch) -> dict[str, Any]:
    """Stub the two outbound Stripe calls and record what the app asked for."""
    calls: dict[str, list[dict[str, Any]]] = {"checkout": [], "portal": []}

    async def create_checkout_session(cfg, **kwargs):
        calls["checkout"].append(kwargs)
        return {"id": "cs_test_123", "url": CHECKOUT_URL}

    async def create_portal_session(cfg, **kwargs):
        calls["portal"].append(kwargs)
        return {"id": "bps_test_123", "url": PORTAL_URL}

    monkeypatch.setattr(
        "deltaseed.features.billing.stripe_api.create_checkout_session", create_checkout_session
    )
    monkeypatch.setattr(
        "deltaseed.features.billing.stripe_api.create_portal_session", create_portal_session
    )
    return calls


@contextlib.asynccontextmanager
async def _own_client(cfg: DeltaSeedConfig) -> AsyncIterator[httpx.AsyncClient]:
    """Build an app from a config that must be fixed before startup."""
    app = create_app(config=cfg)
    async with app.router.lifespan_context(app):
        transport = httpx.ASGITransport(app=app)
        async with httpx.AsyncClient(transport=transport, base_url="http://testserver") as http:
            yield http


async def _tenant_id(client: httpx.AsyncClient) -> str:
    res = await client.get("/api/v1/auth/status")
    return res.json()["active_tenant"]["tenant_id"]


async def _plan(client: httpx.AsyncClient, tenant_id: str) -> str:
    res = await client.get("/api/v1/tenants")
    return next(item["plan"] for item in res.json() if item["tenant_id"] == tenant_id)


async def _sign_in_member(client: httpx.AsyncClient, tenant_id: str) -> None:
    created = await client.post(
        "/api/v1/admin/users",
        json={
            "email": "member@example.com",
            "username": "member",
            "password": "secret123",
            "role": "member",
            "tenant_ids": [tenant_id],
            "tenant_roles": {tenant_id: "member"},
        },
    )
    assert created.status_code == 200, created.text
    await client.post("/api/v1/auth/logout")
    login = await client.post(
        "/api/v1/auth/login", json={"email": "member@example.com", "password": "secret123"}
    )
    assert login.status_code == 200, login.text


def _signature(payload: bytes, secret: str = WEBHOOK_SECRET, *, ts: int | None = None) -> str:
    timestamp = int(time.time()) if ts is None else ts
    digest = hmac.new(
        secret.encode("utf-8"), f"{timestamp}.".encode() + payload, hashlib.sha256
    ).hexdigest()
    return f"t={timestamp},v1={digest}"


def _event(kind: str, obj: dict, event_id: str = "evt_1", *, created: int = 1_800_000_000) -> dict:
    return {"id": event_id, "type": kind, "created": created, "data": {"object": obj}}


def _subscription(
    tenant_id: str,
    price_id: str,
    *,
    status: str = "active",
    customer: str = "cus_123",
    subscription_id: str = "sub_123",
) -> dict:
    return {
        "id": subscription_id,
        "customer": customer,
        "status": status,
        "cancel_at_period_end": False,
        "current_period_end": 1_800_000_000,
        "metadata": {"tenant_id": tenant_id},
        "items": {"data": [{"price": {"id": price_id}}]},
    }


async def _post_event(
    client: httpx.AsyncClient,
    event: dict,
    *,
    secret: str = WEBHOOK_SECRET,
    ts: int | None = None,
    signed_body: bytes | None = None,
) -> httpx.Response:
    payload = json.dumps(event).encode()
    return await client.post(
        WEBHOOK_PATH,
        content=payload,
        headers={
            "Content-Type": "application/json",
            "Stripe-Signature": _signature(signed_body or payload, secret, ts=ts),
        },
    )


async def test_module_stays_unmounted_unless_both_keys_are_present(tmp_path: Path) -> None:
    async def probe(cfg: DeltaSeedConfig) -> tuple[int, int]:
        cfg.storage.sqlite_path = str(tmp_path / f"{id(cfg)}.sqlite")
        cfg.storage.cas_dir = str(tmp_path / f"blobs-{id(cfg)}")
        cfg.server.serve_frontend_dist = False
        async with _own_client(cfg) as client:
            view = await client.get("/api/v1/tenants/tn_x/billing")
            hook = await client.post(WEBHOOK_PATH, content=b"{}")
            return view.status_code, hook.status_code

    off = DeltaSeedConfig()
    assert await probe(off) == (404, 404)

    no_webhook_secret = DeltaSeedConfig()
    no_webhook_secret.billing.enabled = True
    no_webhook_secret.billing.secret_key = SECRET_KEY
    assert await probe(no_webhook_secret) == (404, 404)

    ready = DeltaSeedConfig()
    ready.billing.enabled = True
    ready.billing.secret_key = SECRET_KEY
    ready.billing.webhook_secret = WEBHOOK_SECRET
    view, hook = await probe(ready)
    # Mounted, so the routes answer with their own guard instead of "missing".
    assert view in {401, 403}
    assert hook == 400


async def test_demo_mode_unmounts_billing(config: DeltaSeedConfig) -> None:
    config.demo.enabled = True
    async with _own_client(config) as client:
        assert (await client.get("/api/v1/tenants/tn_x/billing")).status_code == 404
        assert (await client.post(WEBHOOK_PATH, content=b"{}")).status_code == 404


async def test_checkout_uses_the_configured_price(
    config: DeltaSeedConfig, stripe: dict[str, Any]
) -> None:
    async with _own_client(config) as client:
        await register_owner(client)
        tenant_id = await _tenant_id(client)

        res = await client.post(
            f"/api/v1/tenants/{tenant_id}/billing/checkout",
            # A price id in the body is ignored: the server maps the plan it is told to buy.
            json={"plan": "team", "price_id": "price_free_hack"},
        )
        assert res.status_code == 200, res.text
        assert res.json() == {"url": CHECKOUT_URL}

        call = stripe["checkout"][0]
        assert call["price_id"] == PRICES["team"]
        assert call["tenant_id"] == tenant_id
        assert call["customer_id"] == ""
        assert call["customer_email"] == "owner@example.com"
        assert call["success_url"] == f"{BASE}/settings?billing=success"
        assert call["cancel_url"] == f"{BASE}/settings?billing=cancelled"


async def test_checkout_rejects_an_unpurchasable_plan_and_a_foreign_origin(
    config: DeltaSeedConfig, stripe: dict[str, Any]
) -> None:
    async with _own_client(config) as client:
        await register_owner(client)
        tenant_id = await _tenant_id(client)
        url = f"/api/v1/tenants/{tenant_id}/billing/checkout"

        unknown = await client.post(url, json={"plan": "personal"})
        assert unknown.status_code == 400
        assert "not available" in unknown.text

        cross_site = await client.post(
            url, json={"plan": "team"}, headers={"Origin": "https://evil.example"}
        )
        assert cross_site.status_code == 403
        assert stripe["checkout"] == []


async def test_only_an_administrator_can_start_a_purchase(
    config: DeltaSeedConfig, stripe: dict[str, Any]
) -> None:
    async with _own_client(config) as client:
        await register_owner(client)
        tenant_id = await _tenant_id(client)
        url = f"/api/v1/tenants/{tenant_id}/billing/checkout"

        await _sign_in_member(client, tenant_id)
        assert (await client.post(url, json={"plan": "team"})).status_code == 403

        await client.post("/api/v1/auth/logout")
        assert (await client.post(url, json={"plan": "team"})).status_code in {401, 403}
        assert stripe["checkout"] == []


async def test_a_member_sees_the_plan_but_not_the_stripe_identifiers(
    config: DeltaSeedConfig, stripe: dict[str, Any]
) -> None:
    async with _own_client(config) as client:
        await register_owner(client)
        tenant_id = await _tenant_id(client)
        await _post_event(
            client,
            _event(
                "customer.subscription.created",
                _subscription(tenant_id, PRICES["team"]),
            ),
        )

        admin = (await client.get(f"/api/v1/tenants/{tenant_id}/billing")).json()
        assert admin["can_manage"] is True
        assert admin["subscription_id"] == "sub_123"
        assert admin["price_id"] == PRICES["team"]

        await _sign_in_member(client, tenant_id)
        member = (await client.get(f"/api/v1/tenants/{tenant_id}/billing")).json()
        assert member["can_manage"] is False
        assert member["plan"] == "team"
        assert member["subscription_id"] == ""
        assert member["price_id"] == ""


async def test_portal_needs_a_customer_and_then_uses_the_bound_one(
    config: DeltaSeedConfig, stripe: dict[str, Any]
) -> None:
    async with _own_client(config) as client:
        await register_owner(client)
        tenant_id = await _tenant_id(client)
        url = f"/api/v1/tenants/{tenant_id}/billing/portal"

        assert (await client.post(url)).status_code == 400
        assert stripe["portal"] == []

        completed = await _post_event(
            client,
            _event(
                "checkout.session.completed",
                {
                    "customer": "cus_123",
                    "subscription": "sub_123",
                    "client_reference_id": tenant_id,
                    "metadata": {"tenant_id": tenant_id},
                },
            ),
        )
        assert completed.status_code == 200, completed.text
        assert completed.json()["handled"] is True

        res = await client.post(url)
        assert res.status_code == 200, res.text
        assert res.json() == {"url": PORTAL_URL}
        assert stripe["portal"][0]["customer_id"] == "cus_123"
        assert stripe["portal"][0]["return_url"] == f"{BASE}/settings"


@pytest.mark.parametrize("case", ["missing", "wrong_secret", "tampered", "stale"])
async def test_webhook_rejects_anything_it_cannot_verify(
    config: DeltaSeedConfig, case: str
) -> None:
    async with _own_client(config) as client:
        await register_owner(client)
        tenant_id = await _tenant_id(client)
        event = _event(
            "customer.subscription.created", _subscription(tenant_id, PRICES["team"])
        )
        payload = json.dumps(event).encode()

        if case == "missing":
            res = await client.post(WEBHOOK_PATH, content=payload)
        elif case == "wrong_secret":
            res = await _post_event(client, event, secret="whsec_other")
        elif case == "tampered":
            res = await _post_event(client, event, signed_body=payload + b" ")
        else:
            res = await _post_event(client, event, ts=int(time.time()) - 3600)

        assert res.status_code == 400, res.text
        assert await _plan(client, tenant_id) == "personal"


async def test_an_active_subscription_grants_the_mapped_plan_once(
    config: DeltaSeedConfig,
) -> None:
    async with _own_client(config) as client:
        await register_owner(client)
        tenant_id = await _tenant_id(client)
        event = _event(
            "customer.subscription.created", _subscription(tenant_id, PRICES["team"])
        )

        first = await _post_event(client, event)
        assert first.status_code == 200, first.text
        assert first.json()["handled"] is True
        assert first.json()["plan_changed_to"] == "team"
        assert await _plan(client, tenant_id) == "team"

        view = (await client.get(f"/api/v1/tenants/{tenant_id}/billing")).json()
        assert view["status"] == "active"
        assert view["has_customer"] is True
        assert view["current_period_end"].startswith("2027-")

        # Stripe redelivers until it sees a 2xx; the second copy must change nothing.
        again = await _post_event(client, event)
        assert again.status_code == 200
        assert again.json()["duplicate"] is True
        assert await _plan(client, tenant_id) == "team"


async def test_an_unmapped_price_records_the_subscription_without_granting_a_plan(
    config: DeltaSeedConfig,
) -> None:
    async with _own_client(config) as client:
        await register_owner(client)
        tenant_id = await _tenant_id(client)

        res = await _post_event(
            client,
            _event(
                "customer.subscription.updated",
                _subscription(tenant_id, "price_not_configured"),
            ),
        )
        assert res.status_code == 200, res.text
        assert res.json()["plan"] == ""
        assert await _plan(client, tenant_id) == "personal"
        view = (await client.get(f"/api/v1/tenants/{tenant_id}/billing")).json()
        assert view["status"] == "active"


async def test_a_canceled_subscription_falls_back_to_the_free_plan(
    config: DeltaSeedConfig,
) -> None:
    async with _own_client(config) as client:
        await register_owner(client)
        tenant_id = await _tenant_id(client)
        await _post_event(
            client,
            _event(
                "customer.subscription.created",
                _subscription(tenant_id, PRICES["enterprise"]),
            ),
        )
        assert await _plan(client, tenant_id) == "enterprise"

        # past_due is a grace period: Stripe is still retrying the card.
        await _post_event(
            client,
            _event(
                "customer.subscription.updated",
                _subscription(tenant_id, PRICES["enterprise"], status="past_due"),
                event_id="evt_past_due",
            ),
        )
        assert await _plan(client, tenant_id) == "enterprise"

        deleted = await _post_event(
            client,
            _event(
                "customer.subscription.deleted",
                _subscription(tenant_id, PRICES["enterprise"], status="canceled"),
                event_id="evt_deleted",
            ),
        )
        assert deleted.status_code == 200, deleted.text
        assert deleted.json()["plan_changed_to"] == "personal"
        assert await _plan(client, tenant_id) == "personal"


async def test_out_of_order_subscription_updates_preserve_the_latest_plan(
    config: DeltaSeedConfig,
) -> None:
    async with _own_client(config) as client:
        await register_owner(client)
        tenant_id = await _tenant_id(client)
        view_path = f"/api/v1/tenants/{tenant_id}/billing"
        latest = _event(
            "customer.subscription.updated",
            _subscription(tenant_id, PRICES["enterprise"]) | {"cancel_at_period_end": True},
            "evt_scheduled", created=1_800_000_002,
        )
        delayed = _event(
            "customer.subscription.updated", _subscription(tenant_id, PRICES["team"]),
            "evt_delayed", created=1_800_000_001,
        )
        assert (await _post_event(client, latest)).json()["handled"] is True
        view = (await client.get(view_path)).json()
        assert view["plan"] == "enterprise" and view["cancel_at_period_end"] is True
        assert (await _post_event(client, delayed)).json()["handled"] is False
        assert (await _post_event(client, delayed)).json()["duplicate"] is True
        assert (await client.get(view_path)).json() == view

        deleted = _event(
            "customer.subscription.deleted",
            _subscription(tenant_id, PRICES["enterprise"], status="canceled"),
            "evt_deleted", created=1_800_000_003,
        )
        assert (await _post_event(client, deleted)).json()["plan_changed_to"] == "personal"
        # Stripe timestamps have second precision, so an older active snapshot can tie.
        tied = latest | {"id": "evt_tied", "created": deleted["created"]}
        assert (await _post_event(client, tied)).json()["handled"] is False
        view = (await client.get(view_path)).json()
        assert view["plan"] == "personal" and view["status"] == "canceled"

        replacement = _event(
            "customer.subscription.created",
            _subscription(tenant_id, PRICES["team"], subscription_id="sub_new"),
            "evt_replacement", created=1_800_000_004,
        )
        assert (await _post_event(client, replacement)).json()["plan_changed_to"] == "team"


async def test_a_failed_payment_is_recorded_without_touching_the_plan(
    config: DeltaSeedConfig,
) -> None:
    async with _own_client(config) as client:
        await register_owner(client)
        tenant_id = await _tenant_id(client)
        await _post_event(
            client,
            _event(
                "customer.subscription.created", _subscription(tenant_id, PRICES["team"])
            ),
        )

        res = await _post_event(
            client,
            _event("invoice.payment_failed", {"customer": "cus_123"}, event_id="evt_invoice"),
        )
        assert res.status_code == 200, res.text
        view = (await client.get(f"/api/v1/tenants/{tenant_id}/billing")).json()
        assert view["payment_failed_at"]
        assert view["plan"] == "team"


async def test_an_event_cannot_move_a_customer_to_another_workspace(
    config: DeltaSeedConfig,
) -> None:
    async with _own_client(config) as client:
        await register_owner(client)
        tenant_id = await _tenant_id(client)
        other = await client.post("/api/v1/tenants", json={"name": "Other", "plan": "personal"})
        assert other.status_code == 200, other.text
        other_id = other.json()["tenant_id"]

        await _post_event(
            client,
            _event(
                "checkout.session.completed",
                {"customer": "cus_123", "metadata": {"tenant_id": tenant_id}},
            ),
        )

        res = await _post_event(
            client,
            _event(
                "customer.subscription.created",
                _subscription(other_id, PRICES["team"]),
                event_id="evt_hijack",
            ),
        )
        assert res.status_code == 200, res.text
        assert res.json()["handled"] is False
        assert "another workspace" in res.json()["ignored"]
        assert await _plan(client, other_id) == "personal"
        assert await _plan(client, tenant_id) == "personal"


async def test_an_unattributable_event_is_acknowledged_and_ignored(
    config: DeltaSeedConfig,
) -> None:
    async with _own_client(config) as client:
        await register_owner(client)
        res = await _post_event(
            client,
            _event(
                "customer.subscription.updated",
                _subscription("tn_unknown", PRICES["team"], customer="cus_stranger"),
            ),
        )
        assert res.status_code == 200, res.text
        assert res.json() == {
            "received": True,
            "handled": False,
            "reason": "unknown workspace",
        }
