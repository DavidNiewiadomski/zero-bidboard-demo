#!/usr/bin/env python3
"""Minimal preview seed: demo tag in the fixed dev tenant (idempotent)."""

from __future__ import annotations

import os
from uuid import UUID

import psycopg
from zero_blocks.context import TenantContext

from app.audit.writer import AuditAppend, append_audit_event
from app.persistence.database import tenant_connection, tenant_schema_name
from app.persistence.tenant_seeds import seed_tenant_reference_data

DEV_TENANT = UUID("00000000-0000-4000-8000-000000000001")
DEV_USER = UUID("00000000-0000-4000-8000-000000000002")


def main() -> int:
    os.environ.setdefault("DATABASE_URL", "postgresql://bidding:bidding@localhost:5432/bidding")
    ctx = TenantContext(
        tenant_id=DEV_TENANT,
        user_id=DEV_USER,
        platform_role="admin",
        trace_id="seed-preview",
    )
    with tenant_connection(ctx) as conn:
        seed_tenant_reference_data(conn, DEV_TENANT, DEV_USER)
        existing = conn.execute(
            "SELECT id FROM tag WHERE tenant_id = %s::uuid AND lower(name) = lower(%s)",
            (str(DEV_TENANT), "preview"),
        ).fetchone()
        if existing is None:
            conn.execute(
                """
                INSERT INTO tag (tenant_id, created_by, name, color)
                VALUES (%s::uuid, %s::uuid, %s, %s)
                """,
                (str(DEV_TENANT), str(DEV_USER), "preview", "#0f766e"),
            )
            append_audit_event(
                conn,
                ctx,
                AuditAppend(action="tag.created", resource_type="tag", after={"name": "preview"}),
            )
            print("inserted tag 'preview'")
        else:
            print("tag 'preview' already exists")
    print(f"tenant_schema={tenant_schema_name(str(DEV_TENANT))}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())