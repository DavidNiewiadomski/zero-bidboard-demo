from __future__ import annotations

import time
from uuid import UUID

from zero_blocks.context import TenantContext

from app.events.publisher import EventPublisher
from app.events.relay import relay_pending
from app.persistence.database import raw_connection, tenant_connection


def run_relay_once(
    publisher: EventPublisher,
    *,
    tenant_id: UUID | None = None,
    limit: int = 25,
) -> int:
    total = 0
    if tenant_id is not None:
        ctx = TenantContext(
            tenant_id=tenant_id,
            user_id=tenant_id,
            platform_role="system",
            trace_id="outbox-relay",
        )
        with tenant_connection(ctx) as conn:
            total += relay_pending(conn, publisher, limit=limit)
        return total
    with raw_connection() as conn:
        rows = conn.execute(
            "SELECT DISTINCT tenant_id FROM event_outbox WHERE status = 'pending' LIMIT 20",
        ).fetchall()
    for row in rows:
        tid = UUID(str(row["tenant_id"]))
        ctx = TenantContext(tenant_id=tid, user_id=tid, platform_role="system", trace_id="relay")
        with tenant_connection(ctx) as conn:
            total += relay_pending(conn, publisher, limit=limit)
    return total


def run_loop(publisher: EventPublisher, *, interval_sec: float = 0.25) -> None:
    while True:
        run_relay_once(publisher)
        time.sleep(interval_sec)