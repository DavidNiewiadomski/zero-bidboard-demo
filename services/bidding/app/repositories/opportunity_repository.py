from __future__ import annotations

from typing import Any
from uuid import UUID

from psycopg import Connection


class OpportunityRepository:
    def __init__(self, conn: Connection) -> None:
        self._conn = conn

    def create(
        self,
        tenant_id: UUID,
        user_id: UUID,
        *,
        name: str,
        direction: str,
        persona: str,
        source_channel: str,
        stage: str = "inbox",
        assigned_user_id: UUID | None = None,
        due_at: str | None = None,
        due_tz: str | None = None,
    ) -> dict[str, Any]:
        return self._conn.execute(
            """
            INSERT INTO opportunity (
              tenant_id, created_by, name, direction, persona, source_channel,
              stage, assigned_user_id, due_at, due_tz
            ) VALUES (
              %s::uuid, %s::uuid, %s, %s, %s, %s, %s, %s::uuid, %s::timestamptz, %s
            )
            RETURNING id, name, direction, persona, source_channel, stage, state_category,
                      assigned_user_id, due_at, due_tz, row_version, created_at, updated_at
            """,
            (
                str(tenant_id),
                str(user_id),
                name,
                direction,
                persona,
                source_channel,
                stage,
                str(assigned_user_id) if assigned_user_id else None,
                due_at,
                due_tz,
            ),
        ).fetchone()

    def get(self, tenant_id: UUID, opportunity_id: UUID) -> dict[str, Any] | None:
        return self._conn.execute(
            """
            SELECT id, name, direction, persona, source_channel, stage, state_category,
                   assigned_user_id, due_at, due_tz, due_time_confirmed, custom_fields,
                   my_value, row_version, created_at, updated_at, deleted_at
            FROM opportunity
            WHERE tenant_id = %s::uuid AND id = %s::uuid
            """,
            (str(tenant_id), str(opportunity_id)),
        ).fetchone()

    def list_open(
        self,
        tenant_id: UUID,
        *,
        limit: int = 50,
        after_id: str | None = None,
    ) -> list[dict[str, Any]]:
        clauses = ["tenant_id = %s::uuid", "deleted_at IS NULL"]
        params: list[Any] = [str(tenant_id)]
        if after_id:
            clauses.append("id > %s::uuid")
            params.append(after_id)
        params.append(limit)
        sql = f"""
            SELECT id, name, direction, persona, source_channel, stage, state_category,
                   assigned_user_id, due_at, due_tz, my_value, row_version, created_at, updated_at
            FROM opportunity
            WHERE {' AND '.join(clauses)}
            ORDER BY id ASC
            LIMIT %s
        """
        return list(self._conn.execute(sql, params).fetchall())

    def soft_delete(self, tenant_id: UUID, opportunity_id: UUID, user_id: UUID) -> bool:
        row = self._conn.execute(
            """
            UPDATE opportunity
            SET deleted_at = now(), deleted_by = %s::uuid
            WHERE tenant_id = %s::uuid AND id = %s::uuid AND deleted_at IS NULL
            RETURNING id
            """,
            (str(user_id), str(tenant_id), str(opportunity_id)),
        ).fetchone()
        return row is not None