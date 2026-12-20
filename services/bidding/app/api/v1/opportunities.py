from __future__ import annotations

from typing import Annotated, Any
from uuid import UUID

from fastapi import APIRouter, Depends, Header, Query, Request
from pydantic import BaseModel, Field
from zero_blocks.auth import require_tenant_context
from zero_blocks.context import TenantContext

from app.api.filtering import parse_sort
from app.api.idempotency import (
    fingerprint_request,
    idempotency_claim,
    idempotency_lookup,
    idempotency_store,
    replay_response,
    require_idempotency_key,
)
from app.api.pagination import decode_cursor, encode_cursor
from app.api.problem import ProblemError
from app.events.fixtures import sample_payload
from app.events.outbox import write_outbox_event
from app.persistence.database import tenant_connection
from app.domain.lifecycle.service import (
    TransitionError,
    apply_transition,
    dry_run_gates,
    publish_gate_failed,
)
from app.repositories.opportunity_repository import OpportunityRepository
from app.security.masking import mask_record
from app.security.policy import default_membership_for_platform_role
from app.settings import get_settings

router = APIRouter(prefix="/opportunities", tags=["opportunities"])
TenantDep = Annotated[TenantContext, Depends(require_tenant_context)]
OPP_SORT = frozenset({"created_at", "due_at", "name", "stage", "updated_at"})


class OpportunityTransition(BaseModel):
    to_stage: str = Field(min_length=1, max_length=80)
    expected_stage: str = Field(min_length=1, max_length=80)
    reason_code: str | None = Field(default=None, max_length=80)
    note: str | None = Field(default=None, max_length=2000)
    override_gate: bool = False
    override_reason: str | None = Field(default=None, max_length=2000)


class OpportunityCreate(BaseModel):
    name: str = Field(min_length=1, max_length=500)
    direction: str = Field(pattern="^(bid_out|bid_in)$")
    persona: str = Field(
        pattern="^(subcontractor|general_contractor|supplier|owners_rep)$",
    )
    source_channel: str = Field(min_length=1, max_length=80)
    stage: str = Field(default="inbox", max_length=80)
    assigned_user_id: UUID | None = None
    due_at: str | None = None
    due_tz: str | None = Field(default="America/New_York")


def _membership(ctx: TenantContext):
    return default_membership_for_platform_role(
        user_id=ctx.user_id,
        tenant_id=ctx.tenant_id,
        platform_role=ctx.platform_role,
    )


def _serialize(row: dict[str, Any], ctx: TenantContext) -> dict[str, Any]:
    data = {
        "id": str(row["id"]),
        "name": row["name"],
        "direction": row["direction"],
        "persona": row["persona"],
        "source_channel": row["source_channel"],
        "stage": row["stage"],
        "state_category": row.get("state_category"),
        "assigned_user_id": str(row["assigned_user_id"]) if row.get("assigned_user_id") else None,
        "due_at": row["due_at"].isoformat() if row.get("due_at") else None,
        "due_tz": row.get("due_tz"),
        "my_value": row.get("my_value"),
        "row_version": row["row_version"],
        "created_at": row["created_at"].isoformat(),
        "updated_at": row["updated_at"].isoformat(),
    }
    m = _membership(ctx)
    assignee = data["assigned_user_id"]
    return mask_record(m, data, assigned_user_id=assignee)


@router.get("")
def list_opportunities(
    ctx: TenantDep,
    cursor: Annotated[str | None, Query()] = None,
    limit: Annotated[int, Query(ge=1, le=100)] = 50,
    sort: Annotated[str | None, Query()] = None,
) -> dict:
    parse_sort(sort, allowlist=OPP_SORT, default="created_at")
    after_id = None
    if cursor:
        decoded = decode_cursor(get_settings().jwt_secret, cursor=cursor)
        after_id = decoded.get("id")
    with tenant_connection(ctx) as conn:
        rows = OpportunityRepository(conn).list_open(
            ctx.tenant_id,
            limit=limit + 1,
            after_id=after_id,
        )
    has_more = len(rows) > limit
    page = rows[:limit]
    next_cursor = None
    if has_more and page:
        next_cursor = encode_cursor(
            get_settings().jwt_secret,
            sort_key="id",
            last_id=str(page[-1]["id"]),
        )
    return {
        "data": [_serialize(r, ctx) for r in page],
        "next_cursor": next_cursor,
    }


@router.post("", status_code=201)
async def create_opportunity(
    request: Request,
    ctx: TenantDep,
    body: OpportunityCreate,
    idempotency_key: Annotated[str | None, Header(alias="Idempotency-Key")] = None,
) -> dict:
    raw = await request.body()
    key = idempotency_key or require_idempotency_key(request)
    fp = fingerprint_request(request, raw)
    with tenant_connection(ctx) as conn:
        stored = idempotency_lookup(conn, tenant_id=str(ctx.tenant_id), key=key, request_hash=fp)
        if stored:
            return replay_response(stored)
        idempotency_claim(conn, tenant_id=str(ctx.tenant_id), key=key, request_hash=fp)
        row = OpportunityRepository(conn).create(
            ctx.tenant_id,
            ctx.user_id,
            name=body.name,
            direction=body.direction,
            persona=body.persona,
            source_channel=body.source_channel,
            stage=body.stage,
            assigned_user_id=body.assigned_user_id,
            due_at=body.due_at,
            due_tz=body.due_tz,
        )
        oid = row["id"]
        payload = sample_payload("bid.created", oid)
        payload.update(
            {
                "name": body.name,
                "direction": body.direction,
                "persona": body.persona,
                "source_channel": body.source_channel,
                "stage": body.stage,
                "due_at": body.due_at,
                "due_tz": body.due_tz,
            },
        )
        write_outbox_event(
            conn,
            ctx,
            event_type="bid.created",
            entity_id=oid,
            resource_type="opportunity",
            payload=payload,
            row_version=int(row["row_version"]),
        )
        response = _serialize(row, ctx)
        idempotency_store(
            conn,
            tenant_id=str(ctx.tenant_id),
            key=key,
            request_hash=fp,
            status=201,
            body=response,
        )
    return response


@router.get("/{opportunity_id}")
def get_opportunity(ctx: TenantDep, opportunity_id: UUID) -> dict:
    with tenant_connection(ctx) as conn:
        row = OpportunityRepository(conn).get(ctx.tenant_id, opportunity_id)
    if row is None or row.get("deleted_at") is not None:
        raise ProblemError(status=404, code="not_found", title="Not found")
    return _serialize(row, ctx)


def _transition_problem(exc: TransitionError) -> ProblemError:
    if exc.code == "gate_failed":
        blockers = [
            {"type": g.gate_type, "mode": g.mode, "message": g.message} for g in exc.gates
        ]
        return ProblemError(
            status=409,
            code="gate_failed",
            title="Gate failed",
            detail=exc.message,
            extra={"gates": blockers},
        )
    if exc.code == "stage_changed":
        return ProblemError(status=409, code="stage_changed", title="Stage changed", detail=exc.message)
    if exc.code == "illegal_transition":
        return ProblemError(status=422, code="illegal_transition", title="Illegal transition", detail=exc.message)
    if exc.code == "reason_required":
        return ProblemError(status=422, code="reason_required", title="Reason required", detail=exc.message)
    if exc.code == "forbidden":
        return ProblemError(status=403, code="forbidden", title="Forbidden", detail=exc.message)
    return ProblemError(status=400, code=exc.code, title="Transition failed", detail=exc.message)


@router.get("/{opportunity_id}/gates")
def get_opportunity_gates(
    ctx: TenantDep,
    opportunity_id: UUID,
    to_stage: Annotated[str | None, Query()] = None,
) -> dict:
    with tenant_connection(ctx) as conn:
        row = OpportunityRepository(conn).get(ctx.tenant_id, opportunity_id)
        if row is None or row.get("deleted_at") is not None:
            raise ProblemError(status=404, code="not_found", title="Not found")
        checks = dry_run_gates(conn, ctx.tenant_id, dict(row), target_stage=to_stage)
    return {"data": checks, "stage": row["stage"]}


@router.post("/{opportunity_id}/transition")
def transition_opportunity(
    ctx: TenantDep,
    opportunity_id: UUID,
    body: OpportunityTransition,
) -> dict:
    with tenant_connection(ctx) as conn:
        row = OpportunityRepository(conn).get(ctx.tenant_id, opportunity_id)
        if row is None or row.get("deleted_at") is not None:
            raise ProblemError(status=404, code="not_found", title="Not found")
        opp = dict(row)
        try:
            updated = apply_transition(
                conn,
                ctx,
                opp,
                to_stage=body.to_stage,
                expected_stage=body.expected_stage,
                reason_code=body.reason_code,
                note=body.note,
                override_gate=body.override_gate,
                override_reason=body.override_reason,
            )
        except TransitionError as exc:
            if exc.code == "gate_failed":
                publish_gate_failed(
                    conn,
                    ctx,
                    opportunity_id=opportunity_id,
                    to_stage=body.to_stage,
                    gates=exc.gates,
                    row_version=int(opp["row_version"]),
                )
            raise _transition_problem(exc) from exc
    return _serialize(updated, ctx)


@router.delete("/{opportunity_id}", status_code=204)
def delete_opportunity(ctx: TenantDep, opportunity_id: UUID) -> None:
    with tenant_connection(ctx) as conn:
        ok = OpportunityRepository(conn).soft_delete(ctx.tenant_id, opportunity_id, ctx.user_id)
    if not ok:
        raise ProblemError(status=404, code="not_found", title="Not found")