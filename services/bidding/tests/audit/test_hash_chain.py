"""§19.7 hash-chain audit tests."""

from __future__ import annotations

import os
import subprocess
from concurrent.futures import ThreadPoolExecutor, as_completed
from uuid import uuid4

import psycopg
import pytest
from zero_blocks.context import TenantContext

from app.audit.verify import verify_tenant_chain
from app.audit.writer import AuditAppend, append_audit_event
from app.persistence.database import (
    close_pool,
    tenant_connection,
    tenant_schema_name,
)

pytestmark = [pytest.mark.integration, pytest.mark.audit]


def _db_url() -> str:
    return os.getenv("DATABASE_URL", "postgresql://bidding:bidding@localhost:5432/bidding")


def _postgres_up() -> bool:
    try:
        with psycopg.connect(_db_url(), connect_timeout=1):
            return True
    except Exception:
        return False


def _ensure_tenant_schema(tenant_id) -> str:
    schema = tenant_schema_name(str(tenant_id))
    subprocess.run(
        ["uv", "run", "python", "scripts/migrate_tenant.py", "--schema", schema],
        cwd="/agent/zero-bidboard/services/bidding",
        check=True,
        capture_output=True,
    )
    return schema


@pytest.fixture
def audit_tenant():
    if not _postgres_up():
        pytest.skip("postgres not available")
    tenant_id = uuid4()
    user_id = uuid4()
    _ensure_tenant_schema(tenant_id)
    ctx = TenantContext(
        tenant_id=tenant_id,
        user_id=user_id,
        platform_role="admin",
        trace_id="trace-audit",
    )
    yield ctx
    close_pool()


def _append(ctx: TenantContext, n: int, *, suffix: str = "") -> None:
    with tenant_connection(ctx) as conn:
        for i in range(n):
            append_audit_event(
                conn,
                ctx,
                AuditAppend(
                    action=f"test.action{suffix}",
                    resource_type="opportunity",
                    resource_id=uuid4(),
                    after={"i": i},
                ),
            )


@pytest.mark.skipif(not _postgres_up(), reason="postgres not available")
def test_chain_verify_long_run(audit_tenant) -> None:
    _append(audit_tenant, 150)
    with tenant_connection(audit_tenant) as conn:
        result = verify_tenant_chain(conn, audit_tenant.tenant_id)
    assert result.ok
    assert result.events_checked == 150


def _third_seq(conn, tenant_id) -> int:
    row = conn.execute(
        """
        SELECT seq FROM audit_event
        WHERE tenant_id = %s::uuid
        ORDER BY seq ASC
        OFFSET 2 LIMIT 1
        """,
        (str(tenant_id),),
    ).fetchone()
    assert row is not None
    return int(row["seq"])


@pytest.mark.skipif(not _postgres_up(), reason="postgres not available")
def test_tamper_detected(audit_tenant) -> None:
    _append(audit_tenant, 5)
    with tenant_connection(audit_tenant) as conn:
        target_seq = _third_seq(conn, audit_tenant.tenant_id)
        conn.execute("ALTER TABLE audit_event DISABLE TRIGGER audit_event_immutable")
        updated = conn.execute(
            "UPDATE audit_event SET action = 'tampered' WHERE seq = %s",
            (target_seq,),
        ).rowcount
        conn.execute("ALTER TABLE audit_event ENABLE TRIGGER audit_event_immutable")
    assert updated == 1
    with tenant_connection(audit_tenant) as conn:
        result = verify_tenant_chain(conn, audit_tenant.tenant_id)
    assert not result.ok
    assert result.broken_seq == target_seq


@pytest.mark.skipif(not _postgres_up(), reason="postgres not available")
def test_delete_detected(audit_tenant) -> None:
    _append(audit_tenant, 4)
    with tenant_connection(audit_tenant) as conn:
        row = conn.execute(
            """
            SELECT seq FROM audit_event
            WHERE tenant_id = %s::uuid
            ORDER BY seq ASC
            OFFSET 1 LIMIT 1
            """,
            (str(audit_tenant.tenant_id),),
        ).fetchone()
        conn.execute("ALTER TABLE audit_event DISABLE TRIGGER audit_event_immutable")
        conn.execute("DELETE FROM audit_event WHERE seq = %s", (int(row["seq"]),))
        conn.execute("ALTER TABLE audit_event ENABLE TRIGGER audit_event_immutable")
    with tenant_connection(audit_tenant) as conn:
        result = verify_tenant_chain(conn, audit_tenant.tenant_id)
    assert not result.ok


@pytest.mark.skipif(not _postgres_up(), reason="postgres not available")
def test_app_role_cannot_mutate_audit(audit_tenant) -> None:
    _append(audit_tenant, 1)
    with tenant_connection(audit_tenant) as conn:
        conn.execute("SAVEPOINT immutability_check")
        with pytest.raises(psycopg.DatabaseError):
            conn.execute("UPDATE audit_event SET action = 'nope' WHERE seq = 1")
        conn.execute("ROLLBACK TO SAVEPOINT immutability_check")


@pytest.mark.skipif(not _postgres_up(), reason="postgres not available")
def test_parallel_writers_no_fork(audit_tenant) -> None:
    def write_one(i: int) -> None:
        ctx = TenantContext(
            tenant_id=audit_tenant.tenant_id,
            user_id=audit_tenant.user_id,
            platform_role="admin",
            trace_id=f"t{i}",
        )
        with tenant_connection(ctx) as conn:
            append_audit_event(
                conn,
                ctx,
                AuditAppend(action="parallel", resource_type="test", after={"i": i}),
            )

    with ThreadPoolExecutor(max_workers=30) as pool:
        futures = [pool.submit(write_one, i) for i in range(30)]
        for fut in as_completed(futures):
            fut.result()

    with tenant_connection(audit_tenant) as conn:
        count = conn.execute(
            "SELECT COUNT(*) AS c FROM audit_event WHERE tenant_id = %s",
            (str(audit_tenant.tenant_id),),
        ).fetchone()["c"]
        result = verify_tenant_chain(conn, audit_tenant.tenant_id)
    assert count == 30
    assert result.ok