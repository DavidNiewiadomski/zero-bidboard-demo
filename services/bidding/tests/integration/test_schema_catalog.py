"""BB-005: schema catalog and migration smoke tests."""

from __future__ import annotations

import os
import subprocess
import uuid
from pathlib import Path

import psycopg
import pytest

ROOT = Path(__file__).resolve().parents[2]
pytestmark = pytest.mark.integration

MUTABLE_TABLES = {
    "firm",
    "opportunity",
    "org_settings",
    "membership",
}

APPEND_ONLY_TABLES = {
    "audit_event",
    "stage_transition",
}

REQUIRED_COLUMNS = {"tenant_id", "created_at", "created_by"}


def _db_url() -> str:
    return os.getenv("DATABASE_URL", "postgresql://bidding:bidding@localhost:5432/bidding")


def _postgres_up() -> bool:
    try:
        with psycopg.connect(_db_url(), connect_timeout=1):
            return True
    except Exception:
        return False


@pytest.fixture(scope="module")
def tenant_schema() -> str:
    if not _postgres_up():
        pytest.skip("postgres not available")
    schema = f"tenant_{uuid.uuid4().hex[:12]}"
    subprocess.check_call(
        ["uv", "run", "python", "scripts/bootstrap_database.py"],
        cwd=ROOT,
        env={**os.environ, "DATABASE_URL": _db_url()},
    )
    subprocess.check_call(
        ["uv", "run", "python", "scripts/migrate_tenant.py", "--schema", schema],
        cwd=ROOT,
        env={**os.environ, "DATABASE_URL": _db_url()},
    )
    return schema


def test_catalog_columns(tenant_schema: str) -> None:
    with psycopg.connect(_db_url()) as conn:
        with conn.cursor() as cur:
            cur.execute(
                """
                SELECT table_name, column_name
                FROM information_schema.columns
                WHERE table_schema = %s
                """,
                (tenant_schema,),
            )
            by_table: dict[str, set[str]] = {}
            for table, col in cur.fetchall():
                by_table.setdefault(table, set()).add(col)

    for table in MUTABLE_TABLES:
        assert table in by_table, f"missing table {table}"
        cols = by_table[table]
        assert REQUIRED_COLUMNS <= cols
        assert "updated_at" in cols
        assert "row_version" in cols

    for table in APPEND_ONLY_TABLES:
        assert table in by_table
        assert "updated_at" not in by_table[table]
        assert "row_version" not in by_table[table]