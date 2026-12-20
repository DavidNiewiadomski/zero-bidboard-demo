from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Depends
from zero_blocks.auth import require_tenant_context
from zero_blocks.context import TenantContext

from app.security.capabilities import resolve_capabilities
from app.security.policy import default_membership_for_platform_role

router = APIRouter(prefix="/me", tags=["me"])
TenantDep = Annotated[TenantContext, Depends(require_tenant_context)]


@router.get("/capabilities")
async def get_capabilities(ctx: TenantDep) -> dict:
    membership = default_membership_for_platform_role(
        user_id=ctx.user_id,
        tenant_id=ctx.tenant_id,
        platform_role=ctx.platform_role,
    )
    return {"capabilities": resolve_capabilities(membership)}