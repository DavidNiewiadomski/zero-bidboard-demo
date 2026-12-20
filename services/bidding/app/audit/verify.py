from __future__ import annotations

from dataclasses import dataclass
from typing import Any
from uuid import UUID

from psycopg import Connection

from app.audit.canonical import GENESIS_PREV_HASH, compute_entry_hash


@dataclass(frozen=True, slots=True)
class VerifyResult:
    ok: bool
    broken_seq: int | None = None
    reason: str | None = None
    events_checked: int = 0


def verify_tenant_chain(
    conn: Connection,
    tenant_id: UUID,
    *,
    limit: int | None = None,
) -> VerifyResult:
    sql = """
        SELECT *
        FROM audit_event
        WHERE tenant_id = %s::uuid
        ORDER BY seq ASC
    """
    params: list[Any] = [str(tenant_id)]
    if limit is not None:
        sql += " LIMIT %s"
        params.append(limit)

    rows = conn.execute(sql, params).fetchall()
    expected_prev = GENESIS_PREV_HASH
    for row in rows:
        seq = int(row["seq"])
        if row["prev_hash"] != expected_prev:
            return VerifyResult(
                ok=False,
                broken_seq=seq,
                reason="prev_hash_mismatch",
                events_checked=seq,
            )
        material = dict(row)
        computed = compute_entry_hash(expected_prev, material)
        if row["entry_hash"] != computed:
            return VerifyResult(
                ok=False,
                broken_seq=seq,
                reason="entry_hash_mismatch",
                events_checked=seq,
            )
        expected_prev = row["entry_hash"]
    return VerifyResult(ok=True, events_checked=len(rows))