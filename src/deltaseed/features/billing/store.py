"""Optional Stripe billing state, kept in the existing transactional RBAC store.

One record per workspace holds the Stripe customer, the subscription and the plan that
subscription pays for. It is written in a single mutation per webhook event on both
storage backends, and the event-id ledger makes a redelivery a no-op — Stripe retries
until it gets a 2xx, so the handler must be safe to run twice.

A workspace's plan is only ever changed from a signed event. The client-facing routes
read this state and hand out Stripe URLs; they never set a plan.
"""

from __future__ import annotations

from datetime import UTC, datetime
from typing import TYPE_CHECKING, Any

from deltaseed.access_moderation import access_state, workspace_state
from deltaseed.auth import _token_digest
from deltaseed.oauth_terms import required_terms

if TYPE_CHECKING:
    from deltaseed.auth import RBACManager
    from deltaseed.config import BillingConfig

# Stripe subscription statuses that entitle the workspace to the paid plan.
ACTIVE_STATUSES = frozenset({"active", "trialing"})
# Terminal statuses: access ends and the workspace falls back to the free plan.
DOWNGRADE_STATUSES = frozenset({"canceled", "unpaid", "incomplete_expired"})
# These subscription IDs cannot return to a live state. Stripe can recover an
# unpaid subscription, so status alone does not establish order there.
FINAL_STATUSES = frozenset({"canceled", "incomplete_expired"})
# past_due and incomplete are deliberately absent: Stripe retries payment, so the plan
# is kept while the record shows the status and the UI can warn.
MAX_PROCESSED_EVENTS = 512

_EMPTY_RECORD: dict[str, Any] = {
    "customer_id": "",
    "subscription_id": "",
    "status": "",
    "price_id": "",
    "current_period_end": "",
    "cancel_at_period_end": False,
    "payment_failed_at": "",
    "updated_at": "",
    "last_subscription_event_created": 0,
}


class BillingConflict(RuntimeError):
    """An event contradicts what is already recorded for the workspace."""


def _records(state: dict) -> dict[str, dict[str, Any]]:
    return state.setdefault("workspace_billing", {})


def _record(state: dict, tenant_id: str) -> dict[str, Any]:
    return _records(state).setdefault(tenant_id, dict(_EMPTY_RECORD))


def _tenant(state: dict, tenant_id: str) -> dict[str, Any]:
    tenant = _existing_tenant(state, tenant_id)
    if tenant is None or workspace_state(tenant) != "active":
        raise KeyError("Billing is not available for this workspace.")
    return tenant


def _existing_tenant(state: dict, tenant_id: str) -> dict[str, Any] | None:
    return next((item for item in state["tenants"] if item["tenant_id"] == tenant_id), None)


def _member(user: dict | None, tenant_id: str) -> bool:
    return bool(
        user
        and access_state(user) == "active"
        and user.get("role") != "pending"
        and tenant_id in (user.get("tenant_ids") or [user.get("tenant_id")])
    )


def _manage(user: dict, tenant_id: str) -> bool:
    return user.get("role") == "admin" or (user.get("tenant_roles") or {}).get(tenant_id) == "admin"


def _actor(
    rbac: RBACManager, state: dict, tenant_id: str, session: str, *, manage: bool = False
) -> dict:
    """Resolve the caller from a local session.

    A workspace-SSO session is deliberately not enough here: changing how a workspace
    pays for itself needs the local account that owns it, not an identity the customer's
    IdP vouched for.
    """
    user = rbac._session_user(state, session)
    record = state["sessions"][_token_digest(session)]
    if not _member(user, tenant_id) or record.get("is_demo") or required_terms(user):
        raise PermissionError("An active member of this workspace must be signed in.")
    if manage and not _manage(user, tenant_id):
        raise PermissionError("Only a workspace administrator can manage billing.")
    return user


def _view(state: dict, tenant_id: str, user: dict) -> dict[str, Any]:
    record = (state.get("workspace_billing") or {}).get(tenant_id) or {}
    manage = _manage(user, tenant_id)
    return {
        "plan": _tenant(state, tenant_id).get("plan", ""),
        "can_manage": manage,
        "status": record.get("status", ""),
        "current_period_end": record.get("current_period_end", ""),
        "cancel_at_period_end": bool(record.get("cancel_at_period_end")),
        "payment_failed_at": record.get("payment_failed_at") or None,
        "updated_at": record.get("updated_at", ""),
        # Identifiers are administrative detail: a member sees the plan, not the
        # customer's Stripe objects.
        "has_customer": bool(record.get("customer_id")),
        "subscription_id": record.get("subscription_id", "") if manage else "",
        "price_id": record.get("price_id", "") if manage else "",
    }


def _id(value: Any) -> str:
    """Webhook payloads carry ids as strings, or as expanded objects in tests/tools."""
    return value.strip() if isinstance(value, str) else ""


def _iso(value: Any) -> str:
    try:
        return datetime.fromtimestamp(int(value), UTC).isoformat()
    except (TypeError, ValueError, OSError, OverflowError):
        return ""


def _price_id(subscription: dict) -> str:
    items = (subscription.get("items") or {}).get("data")
    for item in items if isinstance(items, list) else []:
        price = (item or {}).get("price")
        if isinstance(price, dict) and (found := _id(price.get("id"))):
            return found
        if found := _id(price):
            return found
    return ""


def _period_end(subscription: dict) -> str:
    if iso := _iso(subscription.get("current_period_end")):
        return iso
    items = (subscription.get("items") or {}).get("data")
    for item in items if isinstance(items, list) else []:
        if iso := _iso((item or {}).get("current_period_end")):
            return iso
    return ""


def _customer_tenant(state: dict, customer_id: str) -> str:
    if not customer_id:
        return ""
    return next(
        (
            tenant_id
            for tenant_id, record in (state.get("workspace_billing") or {}).items()
            if record.get("customer_id") == customer_id
        ),
        "",
    )


def _resolve_tenant(state: dict, claimed: str, customer_id: str) -> str:
    """Attribute an event to a workspace, refusing to move a customer between workspaces."""
    bound = _customer_tenant(state, customer_id)
    if bound and _existing_tenant(state, bound) is None:
        bound = ""
    if claimed and _existing_tenant(state, claimed) is None:
        claimed = ""
    if claimed and bound and bound != claimed:
        raise BillingConflict("That Stripe customer already belongs to another workspace.")
    return claimed or bound


class WorkspaceBilling:
    def __init__(self, rbac: RBACManager, cfg: BillingConfig) -> None:
        self.rbac = rbac
        self.cfg = cfg

    async def view(self, tenant_id: str, session: str) -> dict[str, Any]:
        state = await self.rbac._load()
        return _view(state, tenant_id, _actor(self.rbac, state, tenant_id, session))

    async def checkout_target(self, tenant_id: str, session: str, *, plan: str) -> dict[str, str]:
        """Validate a purchase request and return what Checkout needs.

        The price comes from configuration, never from the caller, so a client cannot
        buy a cheaper plan than the one it names.
        """
        price_id = self.cfg.price_for_plan(plan)
        if not price_id:
            raise ValueError("That plan is not available for purchase.")

        def update(state: dict, commit) -> dict[str, str]:
            _tenant(state, tenant_id)
            user = _actor(self.rbac, state, tenant_id, session, manage=True)
            record = (state.get("workspace_billing") or {}).get(tenant_id) or {}
            return {
                "price_id": price_id,
                "customer_id": str(record.get("customer_id") or ""),
                "email": str(user.get("email") or ""),
            }

        return await self.rbac._mutate(update)

    async def portal_target(self, tenant_id: str, session: str) -> str:
        def update(state: dict, commit) -> str:
            _tenant(state, tenant_id)
            _actor(self.rbac, state, tenant_id, session, manage=True)
            customer_id = str(
                ((state.get("workspace_billing") or {}).get(tenant_id) or {}).get("customer_id") or ""
            )
            if not customer_id:
                raise ValueError("This workspace has no billing account yet.")
            return customer_id

        return await self.rbac._mutate(update)

    async def apply_event(self, event: dict) -> dict[str, Any]:
        """Apply one verified webhook event exactly once."""
        event_id = _id(event.get("id"))
        kind = _id(event.get("type"))
        raw_created = event.get("created")
        created = raw_created if type(raw_created) is int and raw_created > 0 else 0
        obj = (event.get("data") or {}).get("object")
        if not event_id or not kind or not isinstance(obj, dict):
            raise ValueError("The webhook payload is missing an event id, type or object.")

        def update(state: dict, commit) -> dict[str, Any]:
            ledger = state.setdefault("billing_events", {})
            if event_id in ledger:
                return {"duplicate": True, "handled": False}
            result = self._apply(state, kind, obj, created=created)
            ledger[event_id] = datetime.now(UTC).isoformat()
            while len(ledger) > MAX_PROCESSED_EVENTS:
                ledger.pop(next(iter(ledger)))
            commit()
            return result

        return await self.rbac._mutate(update)

    def _apply(self, state: dict, kind: str, obj: dict, *, created: int) -> dict[str, Any]:
        if kind == "checkout.session.completed":
            return self._apply_checkout(state, obj)
        if kind in {
            "customer.subscription.created",
            "customer.subscription.updated",
            "customer.subscription.deleted",
        }:
            return self._apply_subscription(state, kind, obj, created=created)
        if kind == "invoice.payment_failed":
            return self._apply_payment_failed(state, obj)
        return {"handled": False, "reason": "unsupported event type"}

    def _apply_checkout(self, state: dict, obj: dict) -> dict[str, Any]:
        metadata = obj.get("metadata") if isinstance(obj.get("metadata"), dict) else {}
        claimed = _id(metadata.get("tenant_id")) or _id(obj.get("client_reference_id"))
        customer_id = _id(obj.get("customer"))
        tenant_id = _resolve_tenant(state, claimed, customer_id)
        if not tenant_id:
            return {"handled": False, "reason": "unknown workspace"}
        record = _record(state, tenant_id)
        record["customer_id"] = customer_id or record.get("customer_id", "")
        record["subscription_id"] = _id(obj.get("subscription")) or record.get("subscription_id", "")
        record["updated_at"] = datetime.now(UTC).isoformat()
        return {"handled": True, "tenant_id": tenant_id, "event": "checkout.session.completed"}

    def _apply_subscription(
        self, state: dict, kind: str, obj: dict, *, created: int,
    ) -> dict[str, Any]:
        metadata = obj.get("metadata") if isinstance(obj.get("metadata"), dict) else {}
        customer_id = _id(obj.get("customer"))
        tenant_id = _resolve_tenant(state, _id(metadata.get("tenant_id")), customer_id)
        tenant = _existing_tenant(state, tenant_id) if tenant_id else None
        if tenant is None:
            return {"handled": False, "reason": "unknown workspace"}
        status = _id(obj.get("status"))
        price_id = _price_id(obj)
        plan = self.cfg.plan_for_price(price_id)
        record = _record(state, tenant_id)
        last_created = record.get("last_subscription_event_created", 0)
        if created and created < last_created:
            return {"handled": False, "reason": "older subscription event"}

        subscription_id = _id(obj.get("id"))
        if (
            subscription_id
            and subscription_id == record.get("subscription_id")
            and record.get("status") in FINAL_STATUSES
            and status not in FINAL_STATUSES
        ):
            return {"handled": False, "reason": "subscription already ended"}

        record.update(
            customer_id=customer_id or record.get("customer_id", ""),
            subscription_id=subscription_id or record.get("subscription_id", ""),
            status=status,
            price_id=price_id,
            current_period_end=_period_end(obj),
            cancel_at_period_end=bool(obj.get("cancel_at_period_end")),
            updated_at=datetime.now(UTC).isoformat(),
            last_subscription_event_created=max(created, last_created),
        )

        granted = ""
        if status in ACTIVE_STATUSES and plan:
            granted = plan
        elif status in DOWNGRADE_STATUSES:
            granted = self.cfg.free_plan
        # A workspace on a moderation hold keeps its recorded subscription but is not
        # re-granted a plan from an event.
        changed = (
            bool(granted)
            and tenant.get("plan") != granted
            and workspace_state(tenant) == "active"
        )
        if changed:
            tenant["plan"] = granted
        return {
            "handled": True,
            "tenant_id": tenant_id,
            "event": kind,
            "status": status,
            "price_id": price_id,
            "plan": plan,
            "plan_changed_to": granted if changed else "",
        }

    def _apply_payment_failed(self, state: dict, obj: dict) -> dict[str, Any]:
        tenant_id = _resolve_tenant(state, "", _id(obj.get("customer")))
        if not tenant_id:
            return {"handled": False, "reason": "unknown workspace"}
        record = _record(state, tenant_id)
        record["payment_failed_at"] = datetime.now(UTC).isoformat()
        record["updated_at"] = record["payment_failed_at"]
        return {"handled": True, "tenant_id": tenant_id, "event": "invoice.payment_failed"}
