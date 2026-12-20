from __future__ import annotations

import os
import subprocess
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from pathlib import Path
from uuid import UUID

from psycopg import Connection
from zero_blocks.context import TenantContext

from app.persistence.database import tenant_connection, tenant_schema_name
from app.persistence.rowcount import scalar_int
from app.persistence.tenant_seeds import ensure_org_settings, seed_tenant_reference_data

BIDDING_ROOT = Path(__file__).resolve().parents[2]

FORBIDDEN_ENVS = frozenset({"staging", "prod", "production"})


@dataclass(frozen=True, slots=True)
class DemoUser:
    user_id: UUID
    email: str
    roles: tuple[str, ...]
    persona: str


@dataclass(frozen=True, slots=True)
class DemoTenantSpec:
    tenant_id: UUID
    slug: str
    org_name: str
    default_persona: str
    personas_enabled: tuple[str, ...]
    users: tuple[DemoUser, ...]
    opportunity_count: int


DELTA = DemoTenantSpec(
    tenant_id=UUID("00000000-0000-4000-8000-000000000010"),
    slug="delta-mechanical",
    org_name="Delta Mechanical Contractors",
    default_persona="subcontractor",
    personas_enabled=("subcontractor",),
    users=(
        DemoUser(
            UUID("00000000-0000-4000-8000-000000000011"),
            "chief@delta.seed.invalid",
            ("chief_estimator",),
            "subcontractor",
        ),
        DemoUser(
            UUID("00000000-0000-4000-8000-000000000012"),
            "estimator@delta.seed.invalid",
            ("estimator",),
            "subcontractor",
        ),
        DemoUser(
            UUID("00000000-0000-4000-8000-000000000013"),
            "coordinator@delta.seed.invalid",
            ("coordinator",),
            "subcontractor",
        ),
    ),
    opportunity_count=40,
)

KEYSTONE = DemoTenantSpec(
    tenant_id=UUID("00000000-0000-4000-8000-000000000020"),
    slug="keystone-builders",
    org_name="Keystone Builders Group",
    default_persona="general_contractor",
    personas_enabled=("general_contractor",),
    users=(
        DemoUser(
            UUID("00000000-0000-4000-8000-000000000021"),
            "precon@keystone.seed.invalid",
            ("precon_manager",),
            "general_contractor",
        ),
        DemoUser(
            UUID("00000000-0000-4000-8000-000000000022"),
            "estimator@keystone.seed.invalid",
            ("estimator",),
            "general_contractor",
        ),
        DemoUser(
            UUID("00000000-0000-4000-8000-000000000023"),
            "admin@keystone.seed.invalid",
            ("owner_admin",),
            "general_contractor",
        ),
    ),
    opportunity_count=20,
)

ISO_A = DemoTenantSpec(
    tenant_id=UUID("00000000-0000-4000-8000-0000000000a1"),
    slug="iso-a",
    org_name="Iso Tenant A",
    default_persona="general_contractor",
    personas_enabled=("general_contractor",),
    users=(
        DemoUser(
            UUID("00000000-0000-4000-8000-0000000000a2"),
            "user@iso-a.seed.invalid",
            ("estimator",),
            "general_contractor",
        ),
    ),
    opportunity_count=1,
)

ISO_B = DemoTenantSpec(
    tenant_id=UUID("00000000-0000-4000-8000-0000000000b1"),
    slug="iso-b",
    org_name="Iso Tenant B",
    default_persona="general_contractor",
    personas_enabled=("general_contractor",),
    users=(
        DemoUser(
            UUID("00000000-0000-4000-8000-0000000000b2"),
            "user@iso-b.seed.invalid",
            ("estimator",),
            "general_contractor",
        ),
    ),
    opportunity_count=1,
)

DEMO_TENANTS: tuple[DemoTenantSpec, ...] = (DELTA, KEYSTONE, ISO_A, ISO_B)

BID_OUT_STAGES_ROTATION = (
    "inbox",
    "reviewing",
    "go_no_go",
    "kickoff",
    "estimating",
    "leveling_review",
    "ready_to_submit",
    "submitted",
)


def assert_seed_environment() -> None:
    env = os.environ.get("ENVIRONMENT", os.environ.get("ENV", "local")).lower()
    if env in FORBIDDEN_ENVS:
        msg = f"seed_demo_tenants refused: ENVIRONMENT={env}"
        raise RuntimeError(msg)


def migrate_schema(tenant_id: UUID) -> None:
    schema = tenant_schema_name(str(tenant_id))
    subprocess.run(
        ["uv", "run", "python", "scripts/migrate_tenant.py", "--schema", schema],
        cwd=BIDDING_ROOT,
        check=True,
        capture_output=True,
    )


def seed_demo_tenant(
    conn: Connection,
    spec: DemoTenantSpec,
    *,
    freeze_at: datetime | None,
    iso_marker: str | None = None,
) -> None:
    admin = spec.users[0]
    seed_tenant_reference_data(conn, spec.tenant_id, admin.user_id)
    ensure_org_settings(conn, spec.tenant_id, admin.user_id, bidboard_enabled=True)
    conn.execute(
        """
        UPDATE org_settings
        SET default_persona = %s,
            personas_enabled = %s::text[],
            bid_inbox_address = %s
        WHERE tenant_id = %s::uuid
        """,
        (
            spec.default_persona,
            list(spec.personas_enabled),
            f"bids+{spec.slug}@seed.invalid",
            str(spec.tenant_id),
        ),
    )
    firm_name = spec.org_name
    if iso_marker:
        firm_name = f"{spec.org_name} {iso_marker}"
    normalized = firm_name.lower().replace(" ", "")
    exists = conn.execute(
        """
        SELECT id FROM firm WHERE tenant_id = %s::uuid AND name_normalized = %s LIMIT 1
        """,
        (str(spec.tenant_id), normalized),
    ).fetchone()
    if exists is None:
        conn.execute(
            """
            INSERT INTO firm (tenant_id, created_by, name, name_normalized)
            VALUES (%s::uuid, %s::uuid, %s, %s)
            """,
            (str(spec.tenant_id), str(admin.user_id), firm_name, normalized),
        )
    for user in spec.users:
        conn.execute(
            """
            INSERT INTO membership (
              tenant_id, created_by, user_id, roles, persona, personas_allowed,
              pricing_access, submit_permission, preferences
            ) VALUES (%s::uuid, %s::uuid, %s::uuid, %s::text[], %s, %s::text[], 'assigned', true, %s::jsonb)
            ON CONFLICT (tenant_id, user_id) DO UPDATE
            SET roles = EXCLUDED.roles, persona = EXCLUDED.persona, updated_at = now()
            """,
            (
                str(spec.tenant_id),
                str(admin.user_id),
                str(user.user_id),
                list(user.roles),
                user.persona,
                list(spec.personas_enabled),
                '{"email": "' + user.email + '"}',
            ),
        )
    _seed_opportunities(conn, spec, freeze_at=freeze_at, iso_marker=iso_marker)


def _seed_opportunities(
    conn: Connection,
    spec: DemoTenantSpec,
    *,
    freeze_at: datetime | None,
    iso_marker: str | None,
) -> None:
    now = freeze_at or datetime.now(tz=UTC)
    existing = scalar_int(
        conn.execute(
            "SELECT count(*) AS n FROM opportunity WHERE tenant_id = %s::uuid AND deleted_at IS NULL",
            (str(spec.tenant_id),),
        ).fetchone(),
    )
    target = spec.opportunity_count
    if existing >= target:
        return
    assignee = spec.users[1].user_id if len(spec.users) > 1 else spec.users[0].user_id
    for i in range(existing, target):
        stage = BID_OUT_STAGES_ROTATION[i % len(BID_OUT_STAGES_ROTATION)]
        due = now + timedelta(days=7 + (i % 21))
        marker = f" [seed-{spec.slug}]"
        secret = f" {iso_marker}" if iso_marker else ""
        name = f"{spec.org_name} job {i + 1}{marker}{secret}"
        conn.execute(
            """
            INSERT INTO opportunity (
              tenant_id, created_by, name, direction, persona, source_channel,
              stage, assigned_user_id, due_at, due_tz, due_time_confirmed,
              custom_fields
            ) VALUES (
              %s::uuid, %s::uuid, %s, 'bid_out', %s, 'seed',
              %s, %s::uuid, %s, 'America/New_York', true,
              %s::jsonb
            )
            """,
            (
                str(spec.tenant_id),
                str(spec.users[0].user_id),
                name,
                spec.default_persona,
                stage,
                str(assignee),
                due,
                '{"seed": true, "documents_present": true}',
            ),
        )
    if spec.slug == "delta-mechanical":
        _seed_delta_gate_demo(conn, spec, assignee, now)


def _seed_delta_gate_demo(
    conn: Connection,
    spec: DemoTenantSpec,
    assignee: UUID,
    now: datetime,
) -> None:
    """One kickoff job without documents for gate walkthrough in UI."""
    row = conn.execute(
        """
        SELECT id FROM opportunity
        WHERE tenant_id = %s::uuid AND name = %s AND deleted_at IS NULL
        """,
        (str(spec.tenant_id), "Lakeshore County HVAC — gate demo"),
    ).fetchone()
    if row:
        return
    conn.execute(
        """
        INSERT INTO opportunity (
          tenant_id, created_by, name, direction, persona, source_channel,
          stage, assigned_user_id, due_at, due_tz, due_time_confirmed, custom_fields
        ) VALUES (
          %s::uuid, %s::uuid, %s, 'bid_out', 'subcontractor', 'seed',
          'kickoff', %s::uuid, %s, 'America/New_York', true, %s::jsonb
        )
        """,
        (
            str(spec.tenant_id),
            str(spec.users[0].user_id),
            "Lakeshore County HVAC — gate demo",
            str(assignee),
            now + timedelta(days=14),
            '{"seed": true, "documents_present": false}',
        ),
    )


def run_seed(*, freeze_date: str | None = None) -> dict[str, str]:
    assert_seed_environment()
    freeze_at = None
    if freeze_date:
        freeze_at = datetime.fromisoformat(freeze_date).replace(tzinfo=UTC)
    markers: dict[str, str] = {}
    for spec in DEMO_TENANTS:
        migrate_schema(spec.tenant_id)
        marker = None
        if spec.slug.startswith("iso-"):
            marker = f"B-SECRET-{spec.slug}"
            markers[spec.slug] = marker
        ctx = TenantContext(
            tenant_id=spec.tenant_id,
            user_id=spec.users[0].user_id,
            platform_role="admin",
            trace_id="seed-demo",
        )
        with tenant_connection(ctx) as conn:
            seed_demo_tenant(conn, spec, freeze_at=freeze_at, iso_marker=marker)
    schemas = {t.slug: tenant_schema_name(str(t.tenant_id)) for t in DEMO_TENANTS}
    return {**schemas, **markers}