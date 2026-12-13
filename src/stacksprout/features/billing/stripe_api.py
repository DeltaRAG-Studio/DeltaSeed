"""Minimal Stripe REST client.

Only the calls a subscription SaaS needs are implemented — create a Checkout session,
create a Billing Portal session — plus webhook signature verification. Everything else
arrives in webhook payloads, so the template never has to track Stripe's API version
and a deployment does not need the Stripe SDK.

Keys are read from the environment by ``BillingConfig`` and never leave this module:
they go into an ``Authorization`` header and nowhere else, and an upstream error body
is truncated before it becomes a message.
"""

from __future__ import annotations

import hashlib
import hmac
import json
import time
import uuid
from typing import Any

import httpx

from stacksprout.config import BillingConfig

MAX_ERROR_CHARS = 300
SIGNATURE_SCHEME = "v1"


class StripeError(RuntimeError):
    """Stripe rejected the call, or a webhook could not be verified."""


def _headers(cfg: BillingConfig, *, idempotency_key: str = "") -> dict[str, str]:
    headers = {"Authorization": f"Bearer {cfg.resolved_secret_key()}"}
    if idempotency_key:
        headers["Idempotency-Key"] = idempotency_key
    return headers


def _error(status: int, body: str) -> StripeError:
    message = body.strip()
    try:
        parsed = json.loads(body)
        message = str((parsed.get("error") or {}).get("message") or message)
    except (json.JSONDecodeError, AttributeError, TypeError):
        pass
    return StripeError(f"Stripe returned HTTP {status}: {message[:MAX_ERROR_CHARS]}")


async def _post(
    cfg: BillingConfig, path: str, data: dict[str, str], *, idempotency_key: str = ""
) -> dict[str, Any]:
    url = f"{cfg.api_base_url.rstrip('/')}{path}"
    try:
        async with httpx.AsyncClient(timeout=cfg.timeout_seconds, trust_env=False) as client:
            res = await client.post(
                url, data=data, headers=_headers(cfg, idempotency_key=idempotency_key)
            )
    except httpx.HTTPError as exc:
        raise StripeError(f"Stripe is unreachable: {exc.__class__.__name__}.") from exc
    if res.status_code >= 400:
        raise _error(res.status_code, res.text)
    try:
        payload = res.json()
    except json.JSONDecodeError as exc:
        raise StripeError("Stripe returned a response that is not JSON.") from exc
    if not isinstance(payload, dict):
        raise StripeError("Stripe returned an unexpected response.")
    return payload


async def create_checkout_session(
    cfg: BillingConfig,
    *,
    price_id: str,
    tenant_id: str,
    customer_id: str,
    customer_email: str,
    success_url: str,
    cancel_url: str,
) -> dict[str, Any]:
    """Start a subscription Checkout session for one workspace.

    The workspace id travels three ways — ``client_reference_id``, session metadata and
    subscription metadata — so an event can be attributed even when Stripe delivers
    ``customer.subscription.created`` before ``checkout.session.completed``.
    """
    data = {
        "mode": "subscription",
        "line_items[0][price]": price_id,
        "line_items[0][quantity]": "1",
        "success_url": success_url,
        "cancel_url": cancel_url,
        "client_reference_id": tenant_id,
        "metadata[tenant_id]": tenant_id,
        "subscription_data[metadata][tenant_id]": tenant_id,
    }
    if customer_id:
        data["customer"] = customer_id
    elif customer_email:
        data["customer_email"] = customer_email
    return await _post(
        cfg, "/v1/checkout/sessions", data, idempotency_key=f"checkout-{uuid.uuid4().hex}"
    )


async def create_portal_session(
    cfg: BillingConfig, *, customer_id: str, return_url: str
) -> dict[str, Any]:
    """Open Stripe's hosted Billing Portal, where the customer cancels or updates payment."""
    return await _post(
        cfg,
        "/v1/billing_portal/sessions",
        {"customer": customer_id, "return_url": return_url},
        idempotency_key=f"portal-{uuid.uuid4().hex}",
    )


def verify_signature(
    payload: bytes,
    header: str,
    secret: str,
    *,
    tolerance: int = 300,
    now: int | None = None,
) -> None:
    """Verify ``Stripe-Signature`` over the exact bytes Stripe signed.

    The header carries ``t=<unix seconds>,v1=<hex digest>`` (and one ``v1`` per secret
    during a rotation). The digest is HMAC-SHA256 over ``"{t}.{payload}"``; the
    timestamp must be inside the tolerance window, which is what makes a captured
    webhook unusable later.
    """
    if not secret:
        raise StripeError("The Stripe webhook secret is not configured.")
    timestamp = ""
    signatures: list[str] = []
    for part in (header or "").split(","):
        key, _, value = part.strip().partition("=")
        if key == "t":
            timestamp = value
        elif key == SIGNATURE_SCHEME and value:
            signatures.append(value)
    if not timestamp or not signatures:
        raise StripeError("The Stripe-Signature header is missing or malformed.")
    try:
        signed_at = int(timestamp)
    except ValueError as exc:
        raise StripeError("The Stripe-Signature timestamp is not a number.") from exc
    current = int(time.time()) if now is None else now
    if abs(current - signed_at) > max(0, tolerance):
        raise StripeError("The Stripe webhook timestamp is outside the tolerance window.")
    expected = hmac.new(
        secret.encode("utf-8"), f"{timestamp}.".encode() + payload, hashlib.sha256
    ).hexdigest()
    if not any(hmac.compare_digest(expected, candidate) for candidate in signatures):
        raise StripeError("The Stripe webhook signature does not match.")
