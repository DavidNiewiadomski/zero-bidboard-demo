from __future__ import annotations

from typing import Any
from uuid import UUID

from psycopg import Connection


class ConsumerBase:
    """Idempotent consumer using consumed_event dedupe (13.1)."""

    def __init__(self, conn: Connection, *, consumer_name: str, tenant_id: UUID) -> None:
        self._conn = conn
        self._consumer_name = consumer_name
        self._tenant_id = tenant_id

    def already_processed(self, event_id: UUID) -> bool:
        row = self._conn.execute(
            """
            SELECT 1 FROM consumed_event
            WHERE tenant_id = %s::uuid AND event_id = %s::uuid AND consumer_name = %s
            """,
            (str(self._tenant_id), str(event_id), self._consumer_name),
        ).fetchone()
        return row is not None

    def mark_processed(self, event_id: UUID) -> None:
        self._conn.execute(
            """
            INSERT INTO consumed_event (tenant_id, event_id, consumer_name)
            VALUES (%s::uuid, %s::uuid, %s)
            ON CONFLICT (tenant_id, event_id, consumer_name) DO NOTHING
            """,
            (str(self._tenant_id), str(event_id), self._consumer_name),
        )

    def handle_envelope(self, envelope: dict[str, Any]) -> bool:
        """Returns True if handled (first time), False if duplicate."""
        event_id = UUID(envelope["event_id"])
        if self.already_processed(event_id):
            return False
        self.process(envelope)
        self.mark_processed(event_id)
        return True

    def process(self, envelope: dict[str, Any]) -> None:
        raise NotImplementedError