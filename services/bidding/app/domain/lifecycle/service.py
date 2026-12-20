from __future__ import annotations

from typing import Any
from uuid import UUID

from psycopg import Connection
from zero_blocks.context import TenantContext

from app.audit.writer import AuditAppend, append_audit_event
from app.domain.lifecycle.guards import GateResult, failing_gates, evaluate_edge
from app.domain.lifecycle.pipelines import (
    BID_OUT_STAGES,
    STAGE_STATE_CATEGORY,
    is_backward,
    path_forward,
    stage_index,
)
from app.events.fixtures import sample_payload
from app.events.outbox import write_outbox_event


def publish_gate_failed(
    conn: Connection,
    ctx: TenantContext,
    *,
    opportunity_id: UUID,
    to_stage: str,
    gates: list[GateResult],
    row_version: int,
) -> None:
    gate_types = [g.gate_type for g in gates if not g.passed]
    payload = sample_payload("bid.gate_failed", opportunity_id)
    payload.update({"to_stage": to_stage, "gate_types": gate_types})
    write_outbox_event(
        conn,
        ctx,
        event_type="bid.gate_failed",
        entity_id=opportunity_id,
        resource_type="opportunity",
        payload=payload,
        row_version=row_version,
    )


class TransitionError(Exception):
    def __init__(self, code: str, message: str, *, gates: list[GateResult] | None = None) -> None:
        self.code = code
        self.message = message
        self.gates = gates or []
        super().__init__(message)


def _load_org_settings(conn: Connection, tenant_id: UUID) -> dict[str, Any]:
    row = conn.execute(
        "SELECT addendum_gate_mode FROM org_settings WHERE tenant_id = %s::uuid",
        (str(tenant_id),),
    ).fetchone()
    return dict(row) if row else {"addendum_gate_mode": "hard"}


def dry_run_gates(
    conn: Connection,
    tenant_id: UUID,
    opp: dict[str, Any],
    *,
    target_stage: str | None = None,
) -> list[dict[str, Any]]:
    org = _load_org_settings(conn, tenant_id)
    current = opp["stage"]
    results: list[dict[str, Any]] = []
    if target_stage:
        targets = [target_stage]
    else:
        idx = stage_index(current)
        targets = list(BID_OUT_STAGES[idx + 1 : idx + 3])
    for tgt in targets:
        failures = failing_gates(current, tgt, opp=opp, org=org)
        results.append(
            {
                "to_stage": tgt,
                "pass": not failures,
                "blockers": [
                    {"type": g.gate_type, "mode": g.mode, "message": g.message} for g in failures
                ],
            },
        )
    return results


def apply_transition(
    conn: Connection,
    ctx: TenantContext,
    opp: dict[str, Any],
    *,
    to_stage: str,
    expected_stage: str,
    reason_code: str | None,
    note: str | None,
    override_gate: bool,
    override_reason: str | None,
) -> dict[str, Any]:
    if opp["stage"] != expected_stage:
        raise TransitionError("stage_changed", "Stage has changed since read.")
    if opp["stage"] == to_stage:
        return opp

    current = opp["stage"]
    if current in ("submitted", "awaiting_result", "shortlist_interview", "awarded", "closed"):
        if is_backward(current, to_stage) or stage_index(to_stage) < stage_index(current):
            raise TransitionError(
                "illegal_transition",
                "Cannot move backward after submit; use revision path.",
            )

    org = _load_org_settings(conn, ctx.tenant_id)
    edges: list[tuple[str, str]] = []
    if is_backward(current, to_stage):
        if not reason_code:
            raise TransitionError("reason_required", "Backward move requires reason_code.")
        i, j = stage_index(current), stage_index(to_stage)
        for k in range(i, j, -1):
            edges.append((BID_OUT_STAGES[k], BID_OUT_STAGES[k - 1]))
    else:
        path = path_forward(current, to_stage)
        if not path:
            raise TransitionError("illegal_transition", "Invalid forward transition.")
        prev = current
        for nxt in path:
            edges.append((prev, nxt))
            prev = nxt

    all_failures: list[GateResult] = []
    for fr, to in edges:
        all_failures.extend(failing_gates(fr, to, opp=opp, org=org))

    if all_failures:
        hard = [g for g in all_failures if g.mode == "hard"]
        soft = [g for g in all_failures if g.mode == "soft"]
        if hard and not override_gate:
            raise TransitionError("gate_failed", "Gate failed.", gates=all_failures)
        if soft and not override_gate:
            raise TransitionError("gate_failed", "Soft gate failed.", gates=all_failures)
        if override_gate and not override_reason:
            raise TransitionError("reason_required", "Override requires override_reason.")
        hard_fail = [g for g in all_failures if g.mode == "hard"]
        soft_fail = [g for g in all_failures if g.mode == "soft"]
        if hard_fail and ctx.platform_role not in ("admin",):
            raise TransitionError("forbidden", "Hard gate override requires admin.")
        if soft_fail and ctx.platform_role not in ("admin",):
            assignee = opp.get("assigned_user_id")
            if assignee is None or str(assignee) != str(ctx.user_id):
                raise TransitionError(
                    "forbidden",
                    "Soft gate override requires assignee or admin.",
                )

    from_stage = current
    category = STAGE_STATE_CATEGORY.get(to_stage, "open")
    updated = conn.execute(
        """
        UPDATE opportunity
        SET stage = %s, stage_entered_at = now(), state_category = %s, updated_at = now()
        WHERE tenant_id = %s::uuid AND id = %s::uuid AND row_version = %s
        RETURNING id, name, direction, persona, source_channel, stage, state_category,
                  assigned_user_id, due_at, due_tz, due_time_confirmed, custom_fields,
                  row_version, created_at, updated_at, my_value, deleted_at
        """,
        (
            to_stage,
            category,
            str(ctx.tenant_id),
            str(opp["id"]),
            int(opp["row_version"]),
        ),
    ).fetchone()
    if updated is None:
        raise TransitionError("stage_changed", "Stage has changed since read (row_version).")

    conn.execute(
        """
        INSERT INTO stage_transition (
          tenant_id, created_by, entity_type, entity_id, pipeline_kind,
          from_stage, to_stage, actor_id, reason_code, note, override_gate
        ) VALUES (%s::uuid, %s::uuid, 'opportunity', %s::uuid, 'standard', %s, %s, %s::uuid, %s, %s, %s)
        """,
        (
            str(ctx.tenant_id),
            str(ctx.user_id),
            str(opp["id"]),
            from_stage,
            to_stage,
            str(ctx.user_id),
            reason_code,
            note,
            override_gate,
        ),
    )

    append_audit_event(
        conn,
        ctx,
        AuditAppend(
            action="opportunity.stage_changed",
            resource_type="opportunity",
            resource_id=opp["id"],
            after={"from_stage": from_stage, "to_stage": to_stage, "override_gate": override_gate},
        ),
    )

    payload = sample_payload("bid.stage_changed", opp["id"])
    payload.update(
        {
            "opportunity_id": str(opp["id"]),
            "from_stage": from_stage,
            "to_stage": to_stage,
            "from_state_category": opp.get("state_category"),
            "to_state_category": category,
            "reason_code": reason_code,
            "gate_overridden": override_gate,
            "override_reason": override_reason if override_gate else None,
            "via": "api",
        },
    )
    write_outbox_event(
        conn,
        ctx,
        event_type="bid.stage_changed",
        entity_id=opp["id"],
        resource_type="opportunity",
        payload=payload,
        row_version=int(updated["row_version"]),
    )
    if override_gate and all_failures:
        for g in all_failures:
            if not g.passed:
                ov = sample_payload("bid.gate_overridden", opp["id"])
                ov.update(
                    {
                        "gate_type": g.gate_type,
                        "reason": override_reason or "",
                        "approved_by": str(ctx.user_id),
                    },
                )
                write_outbox_event(
                    conn,
                    ctx,
                    event_type="bid.gate_overridden",
                    entity_id=opp["id"],
                    resource_type="opportunity",
                    payload=ov,
                    row_version=int(updated["row_version"]),
                )
    return dict(updated)