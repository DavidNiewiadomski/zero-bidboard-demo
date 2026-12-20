from __future__ import annotations

from uuid import UUID

from psycopg import Connection
from psycopg.types.json import Json

DEFAULT_STAGES: list[tuple[str, str, str, str, str]] = [
    ("general_contractor", "standard", "inbox", "Inbox", "open"),
    ("general_contractor", "standard", "estimating", "Estimating", "open"),
    ("general_contractor", "standard", "submitted", "Submitted", "open"),
    ("subcontractor", "standard", "inbox", "Triage", "open"),
    ("subcontractor", "standard", "estimating", "My Bid", "open"),
]

DEFAULT_REASONS: list[tuple[str, str, str, list[str]]] = [
    ("loss", "price", "Lost on price", ["lost"]),
    ("loss", "capacity", "No capacity", ["lost"]),
    ("no_bid", "scope", "Scope not a fit", ["declined"]),
    ("won", "award", "Awarded", ["won"]),
    ("cancelled", "client", "Client cancelled", ["other"]),
]


def ensure_org_settings(
    conn: Connection,
    tenant_id: UUID,
    created_by: UUID | None = None,
    *,
    bidboard_enabled: bool = False,
) -> None:
    """Expand-only org row; `feature_flags.bidboard` gates the module (FR-ADM-021)."""
    flags = {"bidboard": bidboard_enabled}
    conn.execute(
        """
        INSERT INTO org_settings (tenant_id, created_by, feature_flags)
        VALUES (%s::uuid, %s::uuid, %s::jsonb)
        ON CONFLICT (tenant_id) DO UPDATE
        SET feature_flags = org_settings.feature_flags || EXCLUDED.feature_flags,
            updated_at = now()
        """,
        (str(tenant_id), str(created_by) if created_by else None, Json(flags)),
    )


def seed_tenant_reference_data(
    conn: Connection,
    tenant_id: UUID,
    created_by: UUID | None = None,
) -> None:
    for persona, pipeline, key, label, category in DEFAULT_STAGES:
        conn.execute(
            """
            INSERT INTO stage_config (
              tenant_id, created_by, persona, pipeline_kind, stage_key, label, state_category
            ) VALUES (%s::uuid, %s::uuid, %s, %s, %s, %s, %s)
            ON CONFLICT (tenant_id, persona, pipeline_kind, stage_key) DO NOTHING
            """,
            (
                str(tenant_id),
                str(created_by) if created_by else None,
                persona,
                pipeline,
                key,
                label,
                category,
            ),
        )
    for group_key, code, label, applies in DEFAULT_REASONS:
        conn.execute(
            """
            INSERT INTO reason_code (
              tenant_id, created_by, group_key, code, label, applies_to_result
            ) VALUES (%s::uuid, %s::uuid, %s, %s, %s, %s)
            ON CONFLICT (tenant_id, group_key, code) DO NOTHING
            """,
            (
                str(tenant_id),
                str(created_by) if created_by else None,
                group_key,
                code,
                label,
                applies,
            ),
        )