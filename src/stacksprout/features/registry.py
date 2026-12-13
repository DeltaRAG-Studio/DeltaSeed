"""Feature registry.

Adding an optional module takes three steps:

1. Create ``stacksprout/features/<name>/`` with a ``create_router(svc, access)`` factory.
2. Add a configuration flag (an env var plus a field on the config model).
3. Register a ``Feature`` below.

Anything not registered is simply never mounted, so a module can live in the tree
without exposing endpoints until a deployment opts in.
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass, field
from typing import TYPE_CHECKING, Any

from fastapi import APIRouter, FastAPI

if TYPE_CHECKING:
    from stacksprout.config import StackSproutConfig
    from stacksprout.interfaces.deps import RequestAccess
    from stacksprout.service import StackSproutService

RouterFactory = Callable[["StackSproutService", "RequestAccess"], APIRouter]


@dataclass(frozen=True)
class Feature:
    key: str
    title: str
    description: str
    router_factory: RouterFactory
    enabled: Callable[[StackSproutConfig], bool]
    default_enabled: bool = False
    tags: tuple[str, ...] = field(default_factory=tuple)

    def is_enabled(self, cfg: StackSproutConfig) -> bool:
        return bool(self.enabled(cfg))


def _ai_enabled(cfg: StackSproutConfig) -> bool:
    return cfg.models.llm.enabled and cfg.models.llm.provider != "none"


def _sso_enabled(cfg: StackSproutConfig) -> bool:
    return cfg.sso.enabled


def _load_factory(module: str, attr: str = "create_router") -> RouterFactory:
    def factory(svc: StackSproutService, access: RequestAccess) -> APIRouter:
        from importlib import import_module

        module_obj = import_module(module)
        return getattr(module_obj, attr)(svc, access)

    return factory


FEATURES: tuple[Feature, ...] = (
    Feature(
        key="sso",
        title="Enterprise SSO",
        description=(
            "One OIDC identity provider per workspace: administrator-managed issuer, "
            "test-before-enable, invitation-bound first sign-in, account linking and a "
            "workspace-scoped session. Enable with STACKSPROUT_SSO_ENABLED=1."
        ),
        router_factory=_load_factory("stacksprout.features.sso.router"),
        enabled=_sso_enabled,
        tags=("optional", "auth"),
    ),
    Feature(
        key="ai",
        title="AI chat",
        description=(
            "Conversation storage plus an OpenAI-compatible completion endpoint, with "
            "usage metering. Enable with STACKSPROUT_AI_ENABLED=1."
        ),
        router_factory=_load_factory("stacksprout.features.ai.router"),
        enabled=_ai_enabled,
        tags=("optional", "llm"),
    ),
)


def enabled_features(cfg: StackSproutConfig) -> tuple[Feature, ...]:
    return tuple(feature for feature in FEATURES if feature.is_enabled(cfg))


def mount_features(
    app: FastAPI,
    svc: StackSproutService,
    access: RequestAccess,
) -> tuple[str, ...]:
    """Mount every enabled feature router and return the mounted keys."""
    mounted: list[str] = []
    for feature in FEATURES:
        if not feature.is_enabled(svc.cfg):
            continue
        app.include_router(feature.router_factory(svc, access))
        mounted.append(feature.key)
    return tuple(mounted)


def describe_features(cfg: StackSproutConfig) -> list[dict[str, Any]]:
    return [
        {
            "key": feature.key,
            "title": feature.title,
            "description": feature.description,
            "enabled": feature.is_enabled(cfg),
            "default": feature.default_enabled,
            "tags": list(feature.tags),
        }
        for feature in FEATURES
    ]
