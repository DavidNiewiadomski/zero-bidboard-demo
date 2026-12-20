from __future__ import annotations

from typing import Annotated, Any
from uuid import UUID

from fastapi import APIRouter, Depends, Query
from pydantic import BaseModel, Field
from zero_blocks.auth import require_tenant_context
from zero_blocks.context import TenantContext

from app.api.problem import ProblemError
from app.persistence.database import tenant_connection
from app.persistence.tenant_seeds import seed_tenant_reference_data
from app.repositories.settings_repository import SettingsRepository

router = APIRouter(prefix="/settings", tags=["settings"])
TenantDep = Annotated[TenantContext, Depends(require_tenant_context)]


class RuleProfileCreate(BaseModel):
    name: str = Field(min_length=1, max_length=200)
    owner_type: str = Field(
        pattern="^(public_low_bid|public_best_value|public_qbs|private_competitive|private_negotiated|custom)$",
    )
    rules: dict[str, Any] = Field(default_factory=dict)


class StageLabelPatch(BaseModel):
    label: str = Field(min_length=1, max_length=120)


@router.get("/rule-profiles")
def list_rule_profiles(ctx: TenantDep) -> dict:
    with tenant_connection(ctx) as conn:
        rows = SettingsRepository(conn).list_rule_profiles(ctx.tenant_id)
    return {"data": [_serialize_rule(r) for r in rows]}


@router.post("/rule-profiles", status_code=201)
def create_rule_profile(ctx: TenantDep, body: RuleProfileCreate) -> dict:
    with tenant_connection(ctx) as conn:
        row = SettingsRepository(conn).create_rule_profile(
            ctx.tenant_id,
            ctx.user_id,
            name=body.name,
            owner_type=body.owner_type,
            rules=body.rules,
        )
    return _serialize_rule(row)


@router.get("/stages")
def list_stages(
    ctx: TenantDep,
    persona: Annotated[str | None, Query()] = None,
) -> dict:
    with tenant_connection(ctx) as conn:
        seed_tenant_reference_data(conn, ctx.tenant_id, ctx.user_id)
        rows = SettingsRepository(conn).list_stages(ctx.tenant_id, persona=persona)
    return {"data": [_serialize_stage(r) for r in rows]}


@router.patch("/stages/{stage_id}")
def patch_stage_label(ctx: TenantDep, stage_id: UUID, body: StageLabelPatch) -> dict:
    with tenant_connection(ctx) as conn:
        row = SettingsRepository(conn).update_stage_label(
            ctx.tenant_id,
            stage_id,
            label=body.label,
        )
    if row is None:
        raise ProblemError(status=404, code="not_found", title="Not found")
    return _serialize_stage(row)


@router.get("/reason-codes")
def list_reason_codes(
    ctx: TenantDep,
    group: Annotated[str | None, Query(alias="group")] = None,
) -> dict:
    with tenant_connection(ctx) as conn:
        seed_tenant_reference_data(conn, ctx.tenant_id, ctx.user_id)
        rows = SettingsRepository(conn).list_reason_codes(ctx.tenant_id, group_key=group)
    return {"data": [_serialize_reason(r) for r in rows]}


def _serialize_rule(row: dict) -> dict:
    return {
        "id": str(row["id"]),
        "name": row["name"],
        "owner_type": row["owner_type"],
        "rules": row["rules"],
        "version": row["version"],
        "status": row["status"],
        "row_version": row["row_version"],
    }


def _serialize_stage(row: dict) -> dict:
    return {
        "id": str(row["id"]),
        "persona": row.get("persona"),
        "pipeline_kind": row.get("pipeline_kind"),
        "stage_key": row["stage_key"],
        "label": row["label"],
        "state_category": row.get("state_category"),
        "gate_mode": row.get("gate_mode"),
        "row_version": row["row_version"],
    }


def _serialize_reason(row: dict) -> dict:
    return {
        "id": str(row["id"]),
        "group_key": row["group_key"],
        "code": row["code"],
        "label": row["label"],
        "applies_to_result": row["applies_to_result"],
        "row_version": row["row_version"],
    }