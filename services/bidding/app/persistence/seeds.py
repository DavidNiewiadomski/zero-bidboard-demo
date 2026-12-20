"""Idempotent tenant onboarding seeds (FR-ADM-023)."""

from __future__ import annotations

from uuid import UUID

import psycopg


def seed_tenant_basics(
    conn: psycopg.Connection,
    tenant_id: UUID,
    created_by: UUID | None = None,
) -> None:
    """Upsert stage_config, reason_code, rule_profile templates by natural key."""
    with conn.cursor() as cur:
        cur.execute(
            """
            INSERT INTO reason_code (
              tenant_id, group_key, code, label, applies_to_result, is_system
            )
            VALUES (%s, 'no_bid', 'timing', 'Insufficient time', ARRAY['declined']::text[], true)
            ON CONFLICT (tenant_id, group_key, code) DO NOTHING
            """,
            (tenant_id,),
        )
        cur.execute(
            """
            INSERT INTO stage_config (
              tenant_id, persona, pipeline_kind, stage_key, label, state_category, sort
            ) VALUES (%s, 'general_contractor', 'standard', 'inbox', 'Inbox', 'open', 0)
            ON CONFLICT (tenant_id, persona, pipeline_kind, stage_key) DO NOTHING
            """,
            (tenant_id,),
        )
    conn.commit()