"""Workspace-level policy hooks.

A generated product usually grows per-scope switches ("this workspace may not use
X"). DeltaSeed ships the call sites and a permissive default so features can add
policy without touching routers.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from deltaseed.service import DeltaSeedService


async def tool_scope_denied(svc: DeltaSeedService, tenant_id: str, scope: str) -> bool:
    """Return True when workspace policy disables this scope. Permissive by default."""
    return False
