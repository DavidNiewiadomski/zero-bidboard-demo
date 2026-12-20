from __future__ import annotations

from typing import Any
from uuid import UUID

from psycopg import Connection
from psycopg.types.json import Json


class SettingsRepository:
    def __init__(self, conn: Connection) -> None:
        self._conn = conn

    def list_rule_profiles(self, tenant_id: UUID) -> list[dict[str, Any]]:
        return list(
            self._conn.execute(
                """
                SELECT id, name, owner_type, rules, version, status, row_version
                FROM rule_profile WHERE tenant_id = %s::uuid ORDER BY name, version
                """,
                (str(tenant_id),),
            ).fetchall(),
        )

    def create_rule_profile(
        self,
        tenant_id: UUID,
        user_id: UUID,
        *,
        name: str,
        owner_type: str,
        rules: dict[str, Any],
    ) -> dict[str, Any]:
        return self._conn.execute(
            """
            INSERT INTO rule_profile (tenant_id, created_by, name, owner_type, rules, status)
            VALUES (%s::uuid, %s::uuid, %s, %s, %s::jsonb, 'draft')
            RETURNING id, name, owner_type, rules, version, status, row_version
            """,
            (str(tenant_id), str(user_id), name, owner_type, Json(rules)),
        ).fetchone()

    def list_stages(
        self,
        tenant_id: UUID,
        *,
        persona: str | None = None,
    ) -> list[dict[str, Any]]:
        if persona:
            return list(
                self._conn.execute(
                    """
                    SELECT id, persona, pipeline_kind, stage_key, label, state_category,
                           color, sort, gate_mode, row_version
                    FROM stage_config
                    WHERE tenant_id = %s::uuid AND persona = %s
                    ORDER BY sort, stage_key
                    """,
                    (str(tenant_id), persona),
                ).fetchall(),
            )
        return list(
            self._conn.execute(
                """
                SELECT id, persona, pipeline_kind, stage_key, label, state_category,
                       color, sort, gate_mode, row_version
                FROM stage_config WHERE tenant_id = %s::uuid ORDER BY persona, sort
                """,
                (str(tenant_id),),
            ).fetchall(),
        )

    def update_stage_label(
        self,
        tenant_id: UUID,
        stage_id: UUID,
        *,
        label: str,
    ) -> dict[str, Any] | None:
        return self._conn.execute(
            """
            UPDATE stage_config SET label = %s, updated_at = now()
            WHERE tenant_id = %s::uuid AND id = %s::uuid
            RETURNING id, stage_key, label, row_version
            """,
            (label, str(tenant_id), str(stage_id)),
        ).fetchone()

    def list_reason_codes(
        self,
        tenant_id: UUID,
        *,
        group_key: str | None = None,
    ) -> list[dict[str, Any]]:
        if group_key:
            return list(
                self._conn.execute(
                    """
                    SELECT id, group_key, code, label, applies_to_result, sort, active, row_version
                    FROM reason_code
                    WHERE tenant_id = %s::uuid AND group_key = %s AND active = true
                    ORDER BY sort, code
                    """,
                    (str(tenant_id), group_key),
                ).fetchall(),
            )
        return list(
            self._conn.execute(
                """
                SELECT id, group_key, code, label, applies_to_result, sort, active, row_version
                FROM reason_code WHERE tenant_id = %s::uuid ORDER BY group_key, sort
                """,
                (str(tenant_id),),
            ).fetchall(),
        )