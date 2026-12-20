from __future__ import annotations

from datetime import UTC, datetime
from typing import Any
from uuid import UUID, uuid4

CORE_EVENT_TYPES = frozenset(
    {
        "bid.created",
        "bid.stage_changed",
        "bid.decision_recorded",
        "bid.deadline_approaching",
        "bid.addendum_detected",
        "bid.scored",
        "bid.submitted",
        "bid.awarded",
        "bid.closed",
    },
)

# Extension catalog (BB-018 lifecycle gates); validated like core but not in the §13.1 bootstrap nine.
EXTENSION_EVENT_TYPES = frozenset(
    {
        "bid.gate_failed",
        "bid.gate_overridden",
    },
)

PUBLISHABLE_EVENT_TYPES = CORE_EVENT_TYPES | EXTENSION_EVENT_TYPES


def build_envelope(
    *,
    event_type: str,
    tenant_id: UUID,
    entity_id: UUID,
    actor_id: UUID,
    trace_id: str,
    request_id: str | None,
    resource_type: str,
    payload: dict[str, Any],
    actor_type: str = "user",
    schema_version: int = 1,
    event_id: UUID | None = None,
    occurred_at: datetime | None = None,
    row_version: int | None = None,
) -> dict[str, Any]:
    if event_type not in PUBLISHABLE_EVENT_TYPES:
        msg = f"unsupported event_type in bootstrap catalog: {event_type}"
        raise ValueError(msg)
    eid = event_id or uuid4()
    when = occurred_at or datetime.now(tz=UTC)
    resource: dict[str, Any] = {"type": resource_type, "id": str(entity_id)}
    if row_version is not None:
        resource["row_version"] = row_version
    return {
        "schema_version": str(schema_version),
        "event_id": str(eid),
        "event_type": event_type,
        "tenant_id": str(tenant_id),
        "entity_id": str(entity_id),
        "actor_id": str(actor_id),
        "occurred_at": when.isoformat().replace("+00:00", "Z"),
        "actor": {"type": actor_type, "id": str(actor_id)},
        "trace_id": trace_id,
        "request_id": request_id or trace_id,
        "resource": resource,
        "payload": payload,
    }