"""Stripe billing routes (one subscription per workspace).

Mounted only when the ``billing`` feature is enabled, which requires both Stripe keys:
a deployment that cannot verify a webhook must not hand out Checkout either.

* workspace administrators read the subscription and start Checkout or the Billing
  Portal under ``/api/v1/tenants/{tenant}/billing``;
* ``/api/v1/billing/webhook`` is the only writer of a paid plan and authenticates with
  Stripe's signature over the raw body instead of a session.
"""

from __future__ import annotations

import json
import logging
from typing import Any

import httpx
from fastapi import APIRouter, HTTPException, Request
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field

from stacksprout.engine.demo_mode import reject_in_demo_mode
from stacksprout.features.billing import stripe_api
from stacksprout.features.billing.store import BillingConflict, WorkspaceBilling
from stacksprout.features.billing.stripe_api import StripeError
from stacksprout.interfaces.deps import RequestAccess
from stacksprout.interfaces.origin import resolve_public_origin
from stacksprout.service import StackSproutService

logger = logging.getLogger(__name__)

WEBHOOK_PATH = "/api/v1/billing/webhook"
MAX_WEBHOOK_BYTES = 1 << 20
_PRIVATE = {"Cache-Control": "no-store"}


class CheckoutRequest(BaseModel):
    # A plan name, never a price id: the price comes from configuration.
    plan: str = Field(min_length=1, max_length=32)


def _need_origin(base: str, request: Request) -> None:
    if not base:
        raise ValueError(
            "Set the deployment's public base URL (STACKSPROUT_PUBLIC_BASE_URL) before using billing."
        )
    # A cross-site form or fetch must not be able to start a purchase.
    if request.headers.get("origin") not in {None, base}:
        raise PermissionError("Use the configured origin to manage billing.")


def _http_error(exc: Exception) -> HTTPException:
    if isinstance(exc, PermissionError):
        return HTTPException(403, str(exc), headers=_PRIVATE)
    if isinstance(exc, KeyError):
        return HTTPException(404, str(exc.args[0]), headers=_PRIVATE)
    if isinstance(exc, BillingConflict):
        return HTTPException(409, str(exc), headers=_PRIVATE)
    if isinstance(exc, StripeError):
        return HTTPException(502, str(exc), headers=_PRIVATE)
    return HTTPException(400, str(exc), headers=_PRIVATE)


def _stripe_url(value: Any) -> str:
    """Only ever redirect the browser to a Stripe-hosted https page."""
    if not isinstance(value, str) or not value:
        raise StripeError("Stripe did not return a URL.")
    try:
        url = httpx.URL(value)
    except (httpx.InvalidURL, ValueError) as exc:
        raise StripeError("Stripe returned an invalid URL.") from exc
    host = (url.host or "").lower()
    if url.scheme != "https" or not (host == "stripe.com" or host.endswith(".stripe.com")):
        raise StripeError("Stripe returned a URL outside stripe.com.")
    return value


def create_router(svc: StackSproutService, access: RequestAccess) -> APIRouter:
    router = APIRouter()
    cfg = svc.cfg.billing
    store = WorkspaceBilling(svc.rbac, cfg)
    settings_url = "/api/v1/tenants/{tenant_id}/billing"

    def session(request: Request) -> str:
        return access.extract_session_token(request) or ""

    @router.get(settings_url)
    async def get_billing(tenant_id: str, request: Request) -> JSONResponse:
        reject_in_demo_mode(svc, "Billing")
        try:
            data = await store.view(tenant_id, session(request))
        except (PermissionError, KeyError, ValueError) as exc:
            raise _http_error(exc) from exc
        return JSONResponse(
            {
                **data,
                "free_plan": cfg.free_plan,
                "purchasable_plans": sorted(cfg.price_ids),
            },
            headers=_PRIVATE,
        )

    @router.post(settings_url + "/checkout")
    async def start_checkout(
        tenant_id: str, request: Request, body: CheckoutRequest
    ) -> JSONResponse:
        reject_in_demo_mode(svc, "Billing")
        base = await resolve_public_origin(svc, request)
        try:
            _need_origin(base, request)
            target = await store.checkout_target(tenant_id, session(request), plan=body.plan)
            created = await stripe_api.create_checkout_session(
                cfg,
                price_id=target["price_id"],
                tenant_id=tenant_id,
                customer_id=target["customer_id"],
                customer_email=target["email"],
                success_url=base + cfg.success_path,
                cancel_url=base + cfg.cancel_path,
            )
            url = _stripe_url(created.get("url"))
        except (PermissionError, KeyError, ValueError, StripeError) as exc:
            raise _http_error(exc) from exc
        logger.info("Stripe checkout started for workspace %s (plan %s)", tenant_id, body.plan)
        return JSONResponse({"url": url}, headers=_PRIVATE)

    @router.post(settings_url + "/portal")
    async def start_portal(tenant_id: str, request: Request) -> JSONResponse:
        reject_in_demo_mode(svc, "Billing")
        base = await resolve_public_origin(svc, request)
        try:
            _need_origin(base, request)
            customer_id = await store.portal_target(tenant_id, session(request))
            created = await stripe_api.create_portal_session(
                cfg, customer_id=customer_id, return_url=base + cfg.portal_return_path
            )
            url = _stripe_url(created.get("url"))
        except (PermissionError, KeyError, ValueError, StripeError) as exc:
            raise _http_error(exc) from exc
        logger.info("Stripe billing portal opened for workspace %s", tenant_id)
        return JSONResponse({"url": url}, headers=_PRIVATE)

    @router.post(WEBHOOK_PATH)
    async def webhook(request: Request) -> JSONResponse:
        reject_in_demo_mode(svc, "Billing")
        payload = await request.body()
        if len(payload) > MAX_WEBHOOK_BYTES:
            raise HTTPException(413, "The webhook payload is too large.", headers=_PRIVATE)
        try:
            stripe_api.verify_signature(
                payload,
                request.headers.get("Stripe-Signature", ""),
                cfg.resolved_webhook_secret(),
                tolerance=cfg.webhook_tolerance_seconds,
            )
            event = json.loads(payload)
            if not isinstance(event, dict):
                raise StripeError("The webhook payload is not a Stripe event.")
            result = await store.apply_event(event)
        except (StripeError, ValueError, KeyError) as exc:
            raise HTTPException(400, str(exc), headers=_PRIVATE) from exc
        except BillingConflict as exc:
            # Signed by Stripe, so this is a deployment mix-up rather than an attack, and
            # a retry cannot fix it: acknowledge and log instead of looping.
            logger.warning("Ignored a Stripe event that contradicts stored state: %s", exc)
            return JSONResponse({"received": True, "handled": False, "ignored": str(exc)})
        if result.get("handled") and result.get("price_id") and not result.get("plan"):
            logger.warning(
                "Stripe price %s is not mapped to a plan; workspace %s kept its plan",
                result["price_id"],
                result.get("tenant_id", ""),
            )
        return JSONResponse({"received": True, **result})

    return router
