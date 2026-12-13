"""Platform policy: who may sign up, how long sessions last, who may create workspaces."""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field

from stacksprout.engine.demo_mode import reject_in_demo_mode
from stacksprout.interfaces.deps import RequestAccess
from stacksprout.service import StackSproutService


class PolicyUpdateRequest(BaseModel):
    allow_open_signup: bool | None = None
    default_signup_role: str | None = Field(default=None, pattern="^(member|viewer|pending)$")
    min_password_length: int | None = Field(default=None, ge=6, le=32)
    session_ttl_hours: int | None = Field(default=None, ge=1, le=720)
    allowed_email_domains: list[str] | None = None
    allow_workspace_creation: bool | None = None


def create_router(svc: StackSproutService, access: RequestAccess) -> APIRouter:
    router = APIRouter()

    @router.get("/api/v1/system/policy")
    async def get_policy(
        include_lab: bool = Depends(access.require_settings_access),
    ) -> dict[str, Any]:
        return await svc.rbac.platform_policy()

    @router.put("/api/v1/system/policy")
    async def update_policy(
        body: PolicyUpdateRequest,
        allowed: bool = Depends(access.require_settings_access),
    ) -> dict[str, Any]:
        reject_in_demo_mode(svc, "Platform policy changes")
        if not allowed:
            raise HTTPException(
                status_code=403,
                detail="Register a platform administrator to change the platform policy.",
            )
        return await svc.rbac.update_policy(**body.model_dump(exclude_none=True))

    return router
