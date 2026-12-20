from __future__ import annotations

from dataclasses import dataclass
from typing import Any


@dataclass(frozen=True, slots=True)
class GateResult:
    gate_type: str
    mode: str  # hard | soft | off
    passed: bool
    message: str


def _cf(opp: dict[str, Any], key: str, default: Any = None) -> Any:
    cf = opp.get("custom_fields") or {}
    if isinstance(cf, dict):
        return cf.get(key, default)
    return default


def evaluate_edge(
    from_stage: str,
    to_stage: str,
    *,
    opp: dict[str, Any],
    org: dict[str, Any] | None,
) -> list[GateResult]:
    org = org or {}
    addendum_mode = org.get("addendum_gate_mode", "hard")
    gates: list[GateResult] = []

    if from_stage == "inbox" and to_stage == "reviewing":
        ok = opp.get("assigned_user_id") is not None
        gates.append(
            GateResult(
                "assignee_present",
                "hard",
                ok,
                "An assignee is required before reviewing.",
            ),
        )

    if from_stage == "reviewing" and to_stage == "go_no_go":
        ok = opp.get("due_at") is not None and bool(opp.get("due_time_confirmed"))
        gates.append(
            GateResult(
                "due_at_confirmed",
                "hard",
                ok,
                "Due date and confirmed time are required.",
            ),
        )

    if from_stage == "go_no_go" and to_stage == "kickoff":
        decision = _cf(opp, "decision")
        ok = decision in ("go", "conditional_go")
        gates.append(
            GateResult(
                "decision_recorded",
                "hard",
                ok,
                "A go/no-go decision must be recorded.",
            ),
        )

    if from_stage == "kickoff" and to_stage == "estimating":
        docs = _cf(opp, "documents_present", False)
        gates.append(
            GateResult(
                "documents_present",
                "hard",
                bool(docs),
                "Documents or plan-room link required (preview: set custom_fields.documents_present).",
            ),
        )

    if to_stage == "ready_to_submit" and from_stage in (
        "leveling_review",
        "estimating",
    ):
        unacked = int(_cf(opp, "unacked_addenda_count", 0))
        ok = unacked == 0
        gates.append(
            GateResult(
                "addenda_acknowledged",
                addendum_mode,
                ok,
                f"{unacked} addenda not acknowledged.",
            ),
        )

    return gates


def failing_gates(
    from_stage: str,
    to_stage: str,
    *,
    opp: dict[str, Any],
    org: dict[str, Any] | None,
) -> list[GateResult]:
    return [g for g in evaluate_edge(from_stage, to_stage, opp=opp, org=org) if not g.passed]