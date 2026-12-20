from __future__ import annotations

from uuid import UUID

from psycopg import Connection

from app.events.publisher import EventPublisher

SOURCE = "zero.bidding"


def relay_pending(
    conn: Connection,
    publisher: EventPublisher,
    *,
    limit: int = 25,
) -> int:
    rows = conn.execute(
        """
        SELECT id, event_type, payload
        FROM event_outbox
        WHERE status = 'pending'
        ORDER BY created_at
        FOR UPDATE SKIP LOCKED
        LIMIT %s
        """,
        (limit,),
    ).fetchall()
    sent = 0
    for row in rows:
        detail = row["payload"]
        if isinstance(detail, str):
            import json

            detail = json.loads(detail)
        publisher.publish(source=SOURCE, detail_type=row["event_type"], detail=detail)
        conn.execute(
            """
            UPDATE event_outbox
            SET status = 'sent', published_at = now(), attempts = attempts + 1
            WHERE id = %s::uuid
            """,
            (str(row["id"]),),
        )
        sent += 1
    return sent


def mark_failed(conn: Connection, outbox_id: UUID, error: str) -> None:
    conn.execute(
        """
        UPDATE event_outbox
        SET status = 'failed', attempts = attempts + 1, last_error = %s
        WHERE id = %s::uuid
        """,
        (error[:2000], str(outbox_id)),
    )