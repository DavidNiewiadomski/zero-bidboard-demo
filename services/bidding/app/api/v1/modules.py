from __future__ import annotations

from fastapi import APIRouter

from app.api.problem import ProblemError
from app.api.v1.router import TenantDep
from app.persistence.database import tenant_connection
from app.security.module_enabled import BIDBOARD_MODULE, bidboard_enabled_for_tenant

router = APIRouter(prefix="/me", tags=["modules"])


@router.get("/modules")
def list_my_modules(ctx: TenantDep) -> dict:
    """Bridge-compatible module list when bidboard is enabled (FR-ADM-021)."""
    with tenant_connection(ctx) as conn:
        if not bidboard_enabled_for_tenant(conn, ctx.tenant_id):
            raise ProblemError(
                status=404,
                code="module_disabled",
                title="Module not available",
            )
    return {"modules": [BIDBOARD_MODULE]}