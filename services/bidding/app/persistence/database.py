from __future__ import annotations

from collections.abc import Generator, Iterator
from contextlib import contextmanager

from psycopg import Connection
from psycopg.rows import dict_row
from psycopg_pool import ConnectionPool
from zero_blocks.context import TenantContext

from app.settings import get_settings

_pool: ConnectionPool | None = None


def get_pool() -> ConnectionPool:
    global _pool
    if _pool is None:
        settings = get_settings()
        _pool = ConnectionPool(
            conninfo=settings.database_url,
            min_size=1,
            max_size=10,
            kwargs={"row_factory": dict_row},
        )
    return _pool


def tenant_schema_name(tenant_id: str) -> str:
    safe = tenant_id.replace("-", "")
    return f"tenant_{safe[:32]}"


@contextmanager
def tenant_connection(
    ctx: TenantContext,
    *,
    schema: str | None = None,
) -> Iterator[Connection]:
    """Bind search_path and session variables; reset on return to the pool."""
    schema = schema or tenant_schema_name(str(ctx.tenant_id))
    pool = get_pool()
    with pool.connection() as conn:
        with conn.transaction():
            _bind_tenant(conn, schema, ctx)
            try:
                yield conn
            finally:
                _reset_session(conn)


def _bind_tenant(conn: Connection, schema: str, ctx: TenantContext) -> None:
    conn.execute(f'SET LOCAL search_path TO "{schema}", bidboard_shared, public')
    conn.execute("SELECT set_config('app.tenant_id', %s, true)", (str(ctx.tenant_id),))
    conn.execute("SELECT set_config('app.user_id', %s, true)", (str(ctx.user_id),))
    conn.execute("SELECT set_config('app.guest_token_id', '', true)")


def _reset_session(conn: Connection) -> None:
    conn.execute("RESET ALL")


def close_pool() -> None:
    global _pool
    if _pool is not None:
        _pool.close()
        _pool = None


@contextmanager
def raw_connection() -> Generator[Connection, None, None]:
    with get_pool().connection() as conn:
        yield conn