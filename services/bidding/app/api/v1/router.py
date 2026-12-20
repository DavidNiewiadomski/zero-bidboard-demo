from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Depends
from zero_blocks.auth import require_tenant_context
from zero_blocks.context import TenantContext
from zero_blocks.logging import bind_log_context, get_logger

router = APIRouter(prefix="/v1")
logger = get_logger(__name__)
TenantDep = Annotated[TenantContext, Depends(require_tenant_context)]


@router.get("/me/ping")
async def ping_authenticated(ctx: TenantDep) -> dict[str, str]:
    bind_log_context(tenant_id=str(ctx.tenant_id), trace_id=ctx.trace_id)
    logger.info("authenticated_ping", extra={"event": "bid.authenticated_ping"})
    return {"status": "ok", "tenant_id": str(ctx.tenant_id)}
