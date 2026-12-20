from __future__ import annotations

from typing import Any
from uuid import UUID

from psycopg import Connection
from zero_blocks.context import TenantContext

from app.persistence.database import tenant_connection


class BaseRepository:
    """All data access is tenant-scoped through TenantContext (never raw tenant_id args)."""

    def __init__(self, ctx: TenantContext, conn: Connection | None = None) -> None:
        self._ctx = ctx
        self._external_conn = conn

    @property
    def tenant_id(self) -> UUID:
        return self._ctx.tenant_id

    def _connection(self):
        if self._external_conn is not None:
            from contextlib import nullcontext

            return nullcontext(self._external_conn)
        return tenant_connection(self._ctx)

    def fetch_one(self, query: str, params: tuple[Any, ...] | None = None) -> dict | None:
        with self._connection() as conn:
            row = conn.execute(query, params or ()).fetchone()
            return dict(row) if row is not None else None

    def fetch_all(self, query: str, params: tuple[Any, ...] | None = None) -> list[dict]:
        with self._connection() as conn:
            return [dict(r) for r in conn.execute(query, params or ()).fetchall()]

    def execute(self, query: str, params: tuple[Any, ...] | None = None) -> None:
        with self._connection() as conn:
            conn.execute(query, params or ())


class FirmRepository(BaseRepository):
    def get_by_id(self, firm_id: UUID) -> dict | None:
        sql = (
            "SELECT id, tenant_id, name FROM firm "
            "WHERE tenant_id = %s AND id = %s AND deleted_at IS NULL"
        )
        return self.fetch_one(sql, (self.tenant_id, firm_id))


def assert_tenant_column(table: str, conn: Connection) -> bool:
    row = conn.execute(
        """
        SELECT 1 FROM information_schema.columns
        WHERE table_schema = current_schema() AND table_name = %s AND column_name = 'tenant_id'
        """,
        (table,),
    ).fetchone()
    return row is not None