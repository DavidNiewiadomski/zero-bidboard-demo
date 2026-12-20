from __future__ import annotations

from app.domain.lifecycle.guards import failing_gates
from app.domain.lifecycle.pipelines import BID_OUT_STAGES, path_forward, stage_index


def test_bid_out_stage_order() -> None:
    assert BID_OUT_STAGES[0] == "inbox"
    assert BID_OUT_STAGES[-1] == "closed"
    assert path_forward("inbox", "reviewing") == ["reviewing"]


def test_documents_present_gate_blocks_kickoff_to_estimating() -> None:
    opp = {"stage": "kickoff", "custom_fields": {}}
    fails = failing_gates("kickoff", "estimating", opp=opp, org={})
    assert any(f.gate_type == "documents_present" for f in fails)


def test_documents_present_passes_with_flag() -> None:
    opp = {"stage": "kickoff", "custom_fields": {"documents_present": True}}
    fails = failing_gates("kickoff", "estimating", opp=opp, org={})
    assert fails == []


def test_addenda_hard_gate() -> None:
    opp = {
        "stage": "leveling_review",
        "custom_fields": {"unacked_addenda_count": 2},
    }
    fails = failing_gates("leveling_review", "ready_to_submit", opp=opp, org={"addendum_gate_mode": "hard"})
    assert fails and fails[0].gate_type == "addenda_acknowledged"


def test_stage_index_unknown() -> None:
    try:
        stage_index("not_a_stage")
    except ValueError:
        return
    raise AssertionError("expected ValueError")