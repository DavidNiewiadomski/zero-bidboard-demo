"""BB-012 / spec §19.4 item 4 (bidboard_shared RLS subset)."""

from __future__ import annotations

import os
import subprocess
import uuid
from pathlib import Path
from uuid import UUID

import psycopg
import pytest

ROOT = Path(__file__).resolve().parents[2]

pytestmark = pytest.mark.tenancy

SHARED_TABLES = (
    "shared_solicitation",
    "shared_solicitation_invitation",
    "shared_addendum",
    "shared_addendum_ack",
    "shared_question",
    "guest_token",
    "submission_delivery",
    "share_grant",
)


def _db_url() -> str:
    return os.getenv("DATABASE_URL", "postgresql://bidding:bidding@localhost:5432/bidding")


def _postgres_up() -> bool:
    try:
        with psycopg.connect(_db_url(), connect_timeout=1):
            return True
    except Exception:
        return False


def _ensure_shared_schema() -> None:
    subprocess.check_call(
        ["uv", "run", "python", "scripts/bootstrap_database.py"],
        cwd=ROOT,
    )


def _roles_ready(conn: psycopg.Connection) -> bool:
    row = conn.execute(
        "SELECT EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'bidding_app')"
        " AND EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'bidding_sharing_fn')",
    ).fetchone()
    return bool(row[0])


def _seed_solicitation(
    conn: psycopg.Connection,
    *,
    issuer: UUID,
    invitee: UUID,
    sol_id: UUID,
) -> UUID:
    """Seed via BYPASSRLS role (issuer + invitation for invitee)."""
    with conn.transaction():
        conn.execute("SET LOCAL ROLE bidding_sharing_fn")
        conn.execute(
            """
            INSERT INTO bidboard_shared.shared_solicitation (
              id, issuer_tenant_id, issuer_solicitation_id, issuer_display_name,
              title, solicitation_type, visibility, due_at, due_tz
            ) VALUES (%s, %s, %s, 'Issuer Co', 'Test Sol', 'IFB', 'invite_only', now() + interval '7 days', 'UTC')
            """,
            (str(sol_id), str(issuer), str(uuid.uuid4())),
        )
        inv_id = uuid.uuid4()
        conn.execute(
            """
            INSERT INTO bidboard_shared.shared_solicitation_invitation (
              id, solicitation_id, issuer_tenant_id, invitee_tenant_id, invitee_firm_name
            ) VALUES (%s, %s, %s, %s, 'Invitee Co')
            """,
            (str(inv_id), str(sol_id), str(issuer), str(invitee)),
        )
        conn.execute("RESET ROLE")
    return sol_id


@pytest.fixture(scope="module")
def shared_seed():
    if not _postgres_up():
        pytest.skip("postgres not available")
    _ensure_shared_schema()
    with psycopg.connect(_db_url()) as conn:
        if not _roles_ready(conn):
            pytest.skip("Postgres roles bidding_app/bidding_sharing_fn not provisioned (needs CREATEROLE)")
    issuer = uuid.uuid4()
    invitee = uuid.uuid4()
    stranger = uuid.uuid4()
    sol_id = uuid.uuid4()
    with psycopg.connect(_db_url()) as conn:
        _seed_solicitation(conn, issuer=issuer, invitee=invitee, sol_id=sol_id)
    return issuer, invitee, stranger, sol_id


@pytest.mark.skipif(not _postgres_up(), reason="postgres not available")
def test_shared_fail_closed_without_context(shared_seed) -> None:
    issuer, _invitee, _stranger, sol_id = shared_seed
    with psycopg.connect(_db_url()) as conn:
        with conn.transaction():
            conn.execute("SET LOCAL ROLE bidding_app")
            conn.execute("SET LOCAL search_path TO bidboard_shared, public")
            count = conn.execute(
                "SELECT count(*) FROM bidboard_shared.shared_solicitation",
            ).fetchone()[0]
            conn.execute("RESET ROLE")
    assert count == 0
    with psycopg.connect(_db_url()) as conn:
        with conn.transaction():
            conn.execute("SET LOCAL ROLE bidding_app")
            conn.execute("SET LOCAL search_path TO bidboard_shared, public")
            conn.execute("SELECT set_config('app.tenant_id', %s, true)", (str(issuer),))
            seen = conn.execute(
                "SELECT id FROM bidboard_shared.shared_solicitation WHERE id = %s",
                (str(sol_id),),
            ).fetchall()
            conn.execute("RESET ROLE")
    assert len(seen) == 1


@pytest.mark.skipif(not _postgres_up(), reason="postgres not available")
def test_invitee_sees_solicitation_stranger_does_not(shared_seed) -> None:
    issuer, invitee, stranger, sol_id = shared_seed
    with psycopg.connect(_db_url()) as conn:
        with conn.transaction():
            conn.execute("SET LOCAL ROLE bidding_app")
            conn.execute("SELECT set_config('app.tenant_id', %s, true)", (str(invitee),))
            rows = conn.execute(
                "SELECT id FROM bidboard_shared.shared_solicitation WHERE id = %s",
                (str(sol_id),),
            ).fetchall()
            conn.execute("RESET ROLE")
        assert len(rows) == 1
        with conn.transaction():
            conn.execute("SET LOCAL ROLE bidding_app")
            conn.execute("SELECT set_config('app.tenant_id', %s, true)", (str(stranger),))
            rows2 = conn.execute(
                "SELECT id FROM bidboard_shared.shared_solicitation WHERE id = %s",
                (str(sol_id),),
            ).fetchall()
            conn.execute("RESET ROLE")
        assert rows2 == []


@pytest.mark.skipif(not _postgres_up(), reason="postgres not available")
def test_revoked_invitation_blocks_invitee() -> None:
    if not _postgres_up():
        pytest.skip("postgres not available")
    _ensure_shared_schema()
    issuer = uuid.uuid4()
    invitee = uuid.uuid4()
    sol_id = uuid.uuid4()
    with psycopg.connect(_db_url()) as conn:
        _seed_solicitation(conn, issuer=issuer, invitee=invitee, sol_id=sol_id)
    with psycopg.connect(_db_url()) as conn:
        with conn.transaction():
            conn.execute("SET LOCAL ROLE bidding_sharing_fn")
            conn.execute(
                """
                UPDATE bidboard_shared.shared_solicitation_invitation
                SET revoked_at = now()
                WHERE solicitation_id = %s AND invitee_tenant_id = %s
                """,
                (str(sol_id), str(invitee)),
            )
            conn.execute("RESET ROLE")
        with conn.transaction():
            conn.execute("SET LOCAL ROLE bidding_app")
            conn.execute("SELECT set_config('app.tenant_id', %s, true)", (str(invitee),))
            rows = conn.execute(
                "SELECT id FROM bidboard_shared.shared_solicitation WHERE id = %s",
                (str(sol_id),),
            ).fetchall()
            conn.execute("RESET ROLE")
        assert rows == []


@pytest.mark.skipif(not _postgres_up(), reason="postgres not available")
def test_shared_schema_force_rls_catalog() -> None:
    _ensure_shared_schema()
    with psycopg.connect(_db_url()) as conn:
        for table in SHARED_TABLES:
            row = conn.execute(
                """
                SELECT c.relrowsecurity, c.relforcerowsecurity,
                       (SELECT count(*) FROM pg_policy p WHERE p.polrelid = c.oid)
                FROM pg_class c
                JOIN pg_namespace n ON n.oid = c.relnamespace
                WHERE n.nspname = 'bidboard_shared' AND c.relname = %s
                """,
                (table,),
            ).fetchone()
            assert row is not None, table
            assert row[0] and row[1], f"{table} missing ENABLE/FORCE RLS"
            if table != "guest_token":
                assert row[2] >= 1, f"{table} has no policies"


@pytest.mark.skipif(not _postgres_up(), reason="postgres not available")
def test_app_role_not_superuser_or_bypassrls() -> None:
    with psycopg.connect(_db_url()) as conn:
        if not conn.execute(
            "SELECT EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'bidding_app')",
        ).fetchone()[0]:
            pytest.skip("bidding_app role not provisioned")
        row = conn.execute(
            """
            SELECT rolsuper, COALESCE(rolbypassrls, false)
            FROM pg_roles WHERE rolname = 'bidding_app'
            """
        ).fetchone()
    assert row is not None
    assert not row[0]
    assert not row[1]