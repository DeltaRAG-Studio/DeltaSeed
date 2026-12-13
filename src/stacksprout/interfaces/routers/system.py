"""Service health and infrastructure introspection."""

from __future__ import annotations

import asyncio
from typing import Any

from fastapi import APIRouter, Depends, Request

from stacksprout.interfaces.deps import RequestAccess
from stacksprout.service import StackSproutService


def create_router(svc: StackSproutService, access: RequestAccess) -> APIRouter:
    router = APIRouter()

    @router.get("/api/v1/system/health")
    async def system_health() -> dict[str, Any]:
        return await svc.health()

    @router.get(
        "/api/v1/system/infrastructure",
        dependencies=[Depends(access.require_platform_admin)],
    )
    async def system_infrastructure() -> list[dict[str, Any]]:
        return await asyncio.to_thread(svc.infrastructure_status)

    @router.get("/api/v1/system/whoami")
    async def whoami(request: Request) -> dict[str, Any]:
        rbac, _tenant_id, tenant, user = await access.resolve_tenant_context(request)
        return {
            "rbac_enabled": rbac,
            "tenant": tenant,
            "user": user,
        }

    return router
