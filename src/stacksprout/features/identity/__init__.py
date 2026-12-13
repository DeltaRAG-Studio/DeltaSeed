"""Sign-in extras: email verification, password reset, OAuth providers, passkeys.

The router factory composes the identity surface with the OAuth terms gate, so a
deployment that turns the module off loses both. Everything here degrades on its own:
password reset answers 404 until SMTP allows it, an OAuth provider is only offered once
it is configured, and passkeys work without any configuration at all.
"""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter

from stacksprout.interfaces.deps import RequestAccess
from stacksprout.service import StackSproutService


def create_router(svc: StackSproutService, access: RequestAccess) -> APIRouter:
    from stacksprout.features.identity.router import create_router as create_identity_router
    from stacksprout.features.identity.terms import create_terms_router

    router = APIRouter()
    router.include_router(create_identity_router(svc, access))
    router.include_router(create_terms_router(access))
    return router


def terms_middleware(svc: StackSproutService, access: RequestAccess) -> tuple[type, dict[str, Any]]:
    """The middleware class and its options, for the feature registry to install."""
    from stacksprout.features.identity.terms import OAuthTermsMiddleware

    return OAuthTermsMiddleware, {"access": access}
