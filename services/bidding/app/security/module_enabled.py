from __future__ import annotations

from typing import Annotated
from uuid import UUID

from fastapi import Depends
from psycopg import Connection
from zero_blocks.auth import require_tenant_context
from zero_blocks.context import TenantContext

from app.api.problem import ProblemError
from app.persistence.database import tenant_connection

BIDBOARD_MODULE = {
    "slug": "bidboard",
    "name": "FZ Bid Board",
    "tab_label": "Bid Board",
    "base_path": "/fz-bidboard",
    "icon": "gavel",
}

TenantDep = Annotated[TenantContext, Depends(require_tenant_context)]


def feature_flag_enabled(feature_flags: dict | None, key: str) -> bool:
    if not feature_flags:
        return False
    return bool(feature_flags.get(key))


def bidboard_enabled_for_tenant(conn: Connection, tenant_id: UUID) -> bool:
    row = conn.execute(
        "SELECT feature_flags FROM org_settings WHERE tenant_id = %s::uuid",
        (str(tenant_id),),
    ).fetchone()
    if row is None:
        return False
    flags = row.get("feature_flags")
    if isinstance(flags, dict):
        return feature_flag_enabled(flags, "bidboard")
    return False


def require_bidboard_module(ctx: TenantDep) -> TenantContext:
    with tenant_connection(ctx) as conn:
        if not bidboard_enabled_for_tenant(conn, ctx.tenant_id):
            raise ProblemError(
                status=404,
                code="module_disabled",
                title="Module not available",
                detail="Bid Board is not enabled for this tenant.",
            )
    return ctx


BidboardModuleDep = Annotated[TenantContext, Depends(require_bidboard_module)]