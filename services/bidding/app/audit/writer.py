from __future__ import annotations

from dataclasses import dataclass
from datetime import UTC, datetime
from typing import Any
from uuid import UUID, uuid4

from psycopg import Connection
from psycopg.types.json import Json
from zero_blocks.context import TenantContext

from app.audit.canonical import GENESIS_PREV_HASH, compute_entry_hash


@dataclass(slots=True)
class AuditAppend:
    action: str
    resource_type: str
    resource_id: UUID | None = None
    actor_kind: str = "user"
    actor_org_id: UUID | None = None
    reason: str | None = None
    before: dict[str, Any] | None = None
    after: dict[str, Any] | None = None
    ip: str | None = None
    user_agent: str | None = None
    request_id: str | None = None
    trace_id: str | None = None


def append_audit_event(conn: Connection, ctx: TenantContext, event: AuditAppend) -> int:
    """Append one hash-chained audit row inside the caller's transaction."""
    tenant_id = str(ctx.tenant_id)
    conn.execute(
        "SELECT pg_advisory_xact_lock(hashtext(%s))",
        (f"audit:{tenant_id}",),
    )
    row = conn.execute(
        """
        SELECT entry_hash, seq
        FROM audit_event
        WHERE tenant_id = %s::uuid
        ORDER BY seq DESC
        LIMIT 1
        """,
        (tenant_id,),
    ).fetchone()
    prev_hash = GENESIS_PREV_HASH if row is None else row["entry_hash"]
    next_seq = 1 if row is None else int(row["seq"]) + 1
    event_id = uuid4()
    occurred_at = datetime.now(tz=UTC)

    payload = {
        "id": str(event_id),
        "tenant_id": tenant_id,
        "seq": next_seq,
        "occurred_at": occurred_at,
        "actor_kind": event.actor_kind,
        "actor_ref": str(ctx.user_id),
        "actor_org_id": str(event.actor_org_id) if event.actor_org_id else None,
        "action": event.action,
        "resource_type": event.resource_type,
        "resource_id": str(event.resource_id) if event.resource_id else None,
        "reason": event.reason,
        "before": event.before,
        "after": event.after,
        "ip": event.ip,
        "user_agent": event.user_agent,
        "request_id": event.request_id or ctx.trace_id,
        "trace_id": event.trace_id or ctx.trace_id,
    }
    entry_hash = compute_entry_hash(prev_hash, payload)

    conn.execute(
        """
        INSERT INTO audit_event (
          id, tenant_id, seq, occurred_at, actor_kind, actor_ref, actor_org_id,
          action, resource_type, resource_id, reason,
          before, after, ip, user_agent, request_id, trace_id,
          prev_hash, entry_hash
        ) VALUES (
          %s::uuid, %s::uuid, %s, %s, %s, %s::uuid, %s::uuid,
          %s, %s, %s::uuid, %s,
          %s::jsonb, %s::jsonb, %s::inet, %s, %s, %s,
          %s, %s
        )
        """,
        (
            str(event_id),
            tenant_id,
            next_seq,
            occurred_at,
            event.actor_kind,
            str(ctx.user_id),
            str(event.actor_org_id) if event.actor_org_id else None,
            event.action,
            event.resource_type,
            str(event.resource_id) if event.resource_id else None,
            event.reason,
            Json(event.before) if event.before is not None else None,
            Json(event.after) if event.after is not None else None,
            event.ip,
            event.user_agent,
            payload["request_id"],
            payload["trace_id"],
            prev_hash,
            entry_hash,
        ),
    )
    return next_seq