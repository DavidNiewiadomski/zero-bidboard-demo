from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query
from zero_blocks.auth import require_tenant_context
from zero_blocks.context import TenantContext

from app.audit.verify import verify_tenant_chain
from app.persistence.database import tenant_connection

router = APIRouter(prefix="/audit", tags=["audit"])
TenantDep = Annotated[TenantContext, Depends(require_tenant_context)]


@router.get("/verify")
def get_audit_verify(
    ctx: TenantDep,
    limit: Annotated[int | None, Query(ge=1, le=500_000)] = None,
) -> dict:
    if ctx.platform_role != "admin":
        raise HTTPException(status_code=403, detail="forbidden")
    with tenant_connection(ctx) as conn:
        result = verify_tenant_chain(conn, ctx.tenant_id, limit=limit)
    body = {"ok": result.ok, "events_checked": result.events_checked}
    if not result.ok:
        body["broken_seq"] = result.broken_seq
        body["reason"] = result.reason
    return body