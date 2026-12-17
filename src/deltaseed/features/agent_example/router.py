"""Workspace-scoped Agent example endpoint."""

from __future__ import annotations

from fastapi import APIRouter, HTTPException, Request
from pydantic import BaseModel, Field

from deltaseed.engine.api_keys import AGENT_EXAMPLE_SCOPE
from deltaseed.engine.resource_scopes import tool_scope_denied
from deltaseed.features.agent_example.service import TextStats, analyze_text
from deltaseed.interfaces.deps import RequestAccess
from deltaseed.service import DeltaSeedService


class AnalyzeTextRequest(BaseModel):
    text: str = Field(min_length=1, max_length=8000)


def create_router(svc: DeltaSeedService, access: RequestAccess) -> APIRouter:
    router = APIRouter()

    @router.post("/api/v1/workspaces/{workspace_id}/agent-example/text-stats")
    async def text_stats(workspace_id: str, body: AnalyzeTextRequest, request: Request) -> TextStats:
        ctx = await access.authorize_programmatic(request, scope=AGENT_EXAMPLE_SCOPE)
        if ctx["tenant_id"] != workspace_id:
            raise HTTPException(status_code=403, detail="Choose the workspace for this tool call.")
        if await tool_scope_denied(svc, workspace_id, AGENT_EXAMPLE_SCOPE):
            raise HTTPException(status_code=403, detail="This tool is disabled by workspace policy.")
        return await analyze_text(body.text, tenant_id=workspace_id, usage=svc.usage)

    return router
