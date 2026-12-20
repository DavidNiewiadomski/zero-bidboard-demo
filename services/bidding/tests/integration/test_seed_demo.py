"""BB-015 seed script guards and idempotency."""

from __future__ import annotations

import os
import subprocess
from pathlib import Path

import psycopg
import pytest

ROOT = Path(__file__).resolve().parents[2]

pytestmark = pytest.mark.integration


def _postgres_up() -> bool:
    try:
        psycopg.connect(
            os.getenv("DATABASE_URL", "postgresql://bidding:bidding@localhost:5432/bidding"),
            connect_timeout=1,
        )
        return True
    except Exception:
        return False


@pytest.mark.skipif(not _postgres_up(), reason="postgres not available")
def test_seed_refused_in_prod_env() -> None:
    env = {**os.environ, "ENVIRONMENT": "prod", "DATABASE_URL": os.getenv("DATABASE_URL", "postgresql://bidding:bidding@localhost:5432/bidding")}
    proc = subprocess.run(
        ["uv", "run", "python", "scripts/seed_demo_tenants.py"],
        cwd=ROOT,
        env=env,
        capture_output=True,
        text=True,
    )
    assert proc.returncode == 2
    assert "refused" in proc.stderr.lower()


@pytest.mark.skipif(not _postgres_up(), reason="postgres not available")
def test_seed_idempotent() -> None:
    env = os.environ.copy()
    for _ in range(2):
        proc = subprocess.run(
            ["uv", "run", "python", "scripts/seed_demo_tenants.py"],
            cwd=ROOT,
            env=env,
            capture_output=True,
            text=True,
        )
        assert proc.returncode == 0, proc.stderr
    from zero_blocks.context import TenantContext

    from app.persistence.database import tenant_connection
    from app.persistence.demo_tenants import DELTA
    from app.persistence.rowcount import scalar_int

    ctx = TenantContext(
        tenant_id=DELTA.tenant_id,
        user_id=DELTA.users[0].user_id,
        platform_role="admin",
        trace_id="test-seed",
    )
    with tenant_connection(ctx) as conn:
        count = scalar_int(
            conn.execute(
                "SELECT count(*) AS n FROM opportunity WHERE tenant_id = %s::uuid AND deleted_at IS NULL",
                (str(DELTA.tenant_id),),
            ).fetchone(),
        )
    assert count >= DELTA.opportunity_count