from __future__ import annotations

from typing import Any
from uuid import UUID


def sample_payload(event_type: str, entity_id: UUID) -> dict[str, Any]:
    e = str(entity_id)
    if event_type == "bid.created":
        return {
            "opportunity_id": e,
            "direction": "bid_out",
            "persona": "general_contractor",
            "name": "Preview Job",
            "source_channel": "manual",
            "stage": "inbox",
            "due_at": None,
            "due_tz": "America/New_York",
            "due_time_confirmed": False,
            "assigned_user_id": None,
            "parent_opportunity_id": None,
            "opportunity_group_id": None,
            "origin_rfp_id": None,
            "solicitation_id": None,
            "duplicate_of_candidate_ids": [],
        }
    if event_type == "bid.stage_changed":
        return {
            "opportunity_id": e,
            "from_stage": "inbox",
            "to_stage": "estimating",
        }
    if event_type == "bid.decision_recorded":
        return {"opportunity_id": e, "decision": "go"}
    if event_type == "bid.deadline_approaching":
        return {"opportunity_id": e, "deadline_id": e}
    if event_type == "bid.addendum_detected":
        return {"opportunity_id": e, "addendum_id": e}
    if event_type == "bid.scored":
        return {"opportunity_id": e, "score_id": e}
    if event_type == "bid.submitted":
        return {"opportunity_id": e, "submission_id": e}
    if event_type == "bid.awarded":
        return {"opportunity_id": e, "award_id": e}
    if event_type == "bid.closed":
        return {"opportunity_id": e, "outcome": "won"}
    if event_type == "bid.gate_failed":
        return {"opportunity_id": e, "to_stage": "estimating", "gate_types": ["documents_present"]}
    if event_type == "bid.gate_overridden":
        return {
            "opportunity_id": e,
            "gate_type": "addenda_acknowledged",
            "reason": "preview override",
            "approved_by": e,
        }
    msg = f"no fixture for {event_type}"
    raise KeyError(msg)