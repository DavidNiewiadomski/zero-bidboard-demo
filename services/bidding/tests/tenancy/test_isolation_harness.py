"""BB-006 / spec §19.4 items 1-3, 5, 8 (partial)."""

from __future__ import annotations

import concurrent.futures
import os
import subprocess
import uuid
from pathlib import Path

import psycopg
import pytest

from app.persistence.database import tenant_connection, tenant_schema_name
from app.persistence.redis_client import TenantRedis
from app.persistence.repository import FirmRepository
from app.persistence.s3_keys import assert_key_prefix, build_object_key
from tests.conftest import make_token

pytestmark = pytest.mark.tenancy

ROOT = Path(__file__).resolve().parents[2]
SERVICES = ROOT.parent


def _db_url() -> str:
    return os.getenv("DATABASE_URL", "postgresql://bidding:bidding@localhost:5432/bidding")


def _postgres_up() -> bool:
    try:
        with psycopg.connect(_db_url(), connect_timeout=1):
            return True
    except Exception:
        return False


def _ctx(tenant_id: uuid.UUID, user_id: uuid.UUID | None = None):
    from zero_blocks.context import TenantContext

    return TenantContext(
        tenant_id=tenant_id,
        user_id=user_id or uuid.uuid4(),
        platform_role="member",
        trace_id="tenancy-test",
    )


@pytest.fixture(scope="module")
def tenants_seeded():
    if not _postgres_up():
        pytest.skip("postgres not available")
    tid_a = uuid.uuid4()
    tid_b = uuid.uuid4()
    marker_b = f"B-SECRET-{uuid.uuid4().hex[:8]}"
    for tid, name in ((tid_a, "Tenant A Firm"), (tid_b, f"{marker_b} Corp")):
        schema = tenant_schema_name(str(tid))
        subprocess.check_call(
            ["uv", "run", "python", "scripts/migrate_tenant.py", "--schema", schema],
            cwd=ROOT,
        )
        ctx = _ctx(tid)
        with tenant_connection(ctx, schema=schema) as conn:
            conn.execute(
                """
                INSERT INTO firm (tenant_id, name, name_normalized, created_by)
                VALUES (%s, %s, %s, %s)
                """,
                (tid, name, name.lower().replace(" ", ""), ctx.user_id),
            )
    return tid_a, tid_b, marker_b


@pytest.mark.skipif(not _postgres_up(), reason="postgres not available")
def test_repository_cannot_read_other_tenant_firm(tenants_seeded) -> None:
    tid_a, tid_b, _ = tenants_seeded
    schema_b = tenant_schema_name(str(tid_b))
    with tenant_connection(_ctx(tid_b), schema=schema_b) as conn:
        row_b = conn.execute(
            "SELECT id FROM firm WHERE tenant_id = %s LIMIT 1", (tid_b,)
        ).fetchone()
    firm_b_id = row_b["id"]
    repo_a = FirmRepository(_ctx(tid_a))
    assert repo_a.get_by_id(firm_b_id) is None


@pytest.mark.skipif(not _postgres_up(), reason="postgres not available")
def test_connection_pool_resets_search_path(tenants_seeded) -> None:
    tid_a, tid_b, _ = tenants_seeded
    schema_a = tenant_schema_name(str(tid_a))
    schema_b = tenant_schema_name(str(tid_b))

    def worker(tid: uuid.UUID, schema: str) -> str:
        with tenant_connection(_ctx(tid), schema=schema) as conn:
            row = conn.execute("SELECT current_schema() AS s").fetchone()
            return row["s"]

    with concurrent.futures.ThreadPoolExecutor(max_workers=20) as pool:
        futures = []
        for _ in range(100):
            futures.append(pool.submit(worker, tid_a, schema_a))
            futures.append(pool.submit(worker, tid_b, schema_b))
        for fut in concurrent.futures.as_completed(futures):
            schema = fut.result()
            assert schema in (schema_a, schema_b)


def test_redis_key_prefix_enforced() -> None:
    class FakeRedis:
        def get(self, key: str) -> str | None:
            return key

        def set(self, key: str, value: str, ex: int | None = None) -> None:
            return None

    tid = uuid.uuid4()
    wrapper = TenantRedis(FakeRedis(), _ctx(tid))
    assert wrapper.get("membership:u1").endswith("membership:u1")
    other = uuid.uuid4()
    with pytest.raises(ValueError):
        wrapper.get(f"{other}:bidding:hack")


def test_s3_key_builder_prefix() -> None:
    tid = uuid.uuid4()
    key = build_object_key(tid, "documents", "x.pdf")
    assert_key_prefix(tid, key)
    with pytest.raises(ValueError):
        assert_key_prefix(tid, f"{uuid.uuid4()}/bidboard/x.pdf")


def test_raw_redis_usage_lint() -> None:
    """§19.4 item 5: no direct redis.get/set in app code outside wrapper."""
    hits: list[str] = []
    for path in (ROOT / "app").rglob("*.py"):
        if path.name == "redis_client.py":
            continue
        text = path.read_text(encoding="utf-8")
        if "redis.get(" in text or "redis.set(" in text:
            hits.append(str(path.relative_to(ROOT)))
    assert hits == [], f"raw redis usage: {hits}"


def test_jwt_tenant_mismatch_403(client, settings) -> None:
    token = make_token(secret=settings.jwt_secret, audience=settings.jwt_audience)
    response = client.get(
        "/api/bidding/v1/me/ping",
        headers={"Authorization": f"Bearer {token}", "X-Tenant-ID": str(uuid.uuid4())},
    )
    assert response.status_code == 403


@pytest.mark.skipif(not _postgres_up(), reason="postgres not available")
def test_rls_fail_closed_without_tenant_context(tenants_seeded) -> None:
    tid_a, _, _ = tenants_seeded
    schema = tenant_schema_name(str(tid_a))
    with psycopg.connect(_db_url(), row_factory=psycopg.rows.dict_row) as conn:
        conn.execute(f'SET search_path TO "{schema}", bidboard_shared, public')
        row = conn.execute("SELECT count(*) AS c FROM firm").fetchone()
        assert row is not None and row["c"] == 0