from __future__ import annotations

from typing import Any
from uuid import UUID

from psycopg import Connection
from psycopg.types.json import Json
from zero_blocks.context import TenantContext

from app.events.envelope import PUBLISHABLE_EVENT_TYPES, build_envelope
from app.events.validate import validate_envelope


def write_outbox_event(
    conn: Connection,
    ctx: TenantContext,
    *,
    event_type: str,
    entity_id: UUID,
    resource_type: str,
    payload: dict[str, Any],
    row_version: int | None = None,
) -> UUID:
    """Insert outbox row in the same transaction as the business write (FR-ADM-026)."""
    if event_type not in PUBLISHABLE_EVENT_TYPES:
        msg = f"event_type not in core catalog: {event_type}"
        raise ValueError(msg)
    envelope = build_envelope(
        event_type=event_type,
        tenant_id=ctx.tenant_id,
        entity_id=entity_id,
        actor_id=ctx.user_id,
        trace_id=ctx.trace_id,
        request_id=ctx.trace_id,
        resource_type=resource_type,
        payload=payload,
        row_version=row_version,
    )
    validate_envelope(envelope)
    event_id = UUID(envelope["event_id"])
    conn.execute(
        """
        INSERT INTO event_outbox (id, tenant_id, event_type, schema_version, payload, status)
        VALUES (%s::uuid, %s::uuid, %s, %s, %s::jsonb, 'pending')
        """,
        (
            str(event_id),
            str(ctx.tenant_id),
            event_type,
            int(envelope["schema_version"]),
            Json(envelope),
        ),
    )
    return event_id