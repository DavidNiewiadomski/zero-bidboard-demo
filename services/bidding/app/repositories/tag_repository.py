from __future__ import annotations

from typing import Any
from uuid import UUID

from psycopg import Connection


class TagRepository:
    def __init__(self, conn: Connection) -> None:
        self._conn = conn

    def list_tags(
        self,
        tenant_id: UUID,
        *,
        archived: bool | None = None,
        limit: int = 50,
        after_name: str | None = None,
    ) -> list[dict[str, Any]]:
        clauses = ["tenant_id = %s::uuid"]
        params: list[Any] = [str(tenant_id)]
        if archived is not None:
            clauses.append("archived = %s")
            params.append(archived)
        if after_name is not None:
            clauses.append("name > %s")
            params.append(after_name)
        params.append(limit)
        sql = f"""
            SELECT id, name, color, archived, row_version, created_at, updated_at
            FROM tag
            WHERE {' AND '.join(clauses)}
            ORDER BY name ASC
            LIMIT %s
        """
        return list(self._conn.execute(sql, params).fetchall())

    def create_tag(
        self,
        tenant_id: UUID,
        user_id: UUID,
        *,
        name: str,
        color: str | None,
    ) -> dict[str, Any]:
        return self._conn.execute(
            """
            INSERT INTO tag (tenant_id, created_by, name, color)
            VALUES (%s::uuid, %s::uuid, %s, %s)
            RETURNING id, name, color, archived, row_version, created_at, updated_at
            """,
            (str(tenant_id), str(user_id), name, color),
        ).fetchone()

    def get_tag(self, tenant_id: UUID, tag_id: UUID) -> dict[str, Any] | None:
        return self._conn.execute(
            """
            SELECT id, name, color, archived, row_version, created_at, updated_at
            FROM tag WHERE tenant_id = %s::uuid AND id = %s::uuid
            """,
            (str(tenant_id), str(tag_id)),
        ).fetchone()

    def update_tag(
        self,
        tenant_id: UUID,
        tag_id: UUID,
        *,
        name: str | None,
        color: str | None,
        expected_version: int,
    ) -> dict[str, Any]:
        current = self.get_tag(tenant_id, tag_id)
        if current is None:
            return None  # type: ignore[return-value]
        if int(current["row_version"]) != expected_version:
            raise ValueError("stale_version")
        return self._conn.execute(
            """
            UPDATE tag
            SET name = COALESCE(%s, name),
                color = COALESCE(%s, color),
                updated_at = now()
            WHERE tenant_id = %s::uuid AND id = %s::uuid AND row_version = %s
            RETURNING id, name, color, archived, row_version, created_at, updated_at
            """,
            (name, color, str(tenant_id), str(tag_id), expected_version),
        ).fetchone()