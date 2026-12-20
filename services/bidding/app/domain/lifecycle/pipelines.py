from __future__ import annotations

BID_OUT_STAGES: tuple[str, ...] = (
    "inbox",
    "reviewing",
    "go_no_go",
    "kickoff",
    "estimating",
    "leveling_review",
    "ready_to_submit",
    "submitted",
    "awaiting_result",
    "shortlist_interview",
    "awarded",
    "closed",
)

TERMINAL_OR_LATE = frozenset({"submitted", "awaiting_result", "shortlist_interview", "awarded", "closed"})

STAGE_STATE_CATEGORY: dict[str, str] = {
    "awarded": "won",
    "closed": "lost",  # default; close flow sets explicitly
    **{s: "open" for s in BID_OUT_STAGES if s not in ("awarded", "closed")},
}


def stage_index(stage: str) -> int:
    try:
        return BID_OUT_STAGES.index(stage)
    except ValueError as err:
        msg = f"unknown stage: {stage}"
        raise ValueError(msg) from err


def path_forward(from_stage: str, to_stage: str) -> list[str]:
    """Stages stepped through on a forward move (exclusive of from, inclusive of to)."""
    i, j = stage_index(from_stage), stage_index(to_stage)
    if j <= i:
        return []
    return list(BID_OUT_STAGES[i + 1 : j + 1])


def is_backward(from_stage: str, to_stage: str) -> bool:
    return stage_index(to_stage) < stage_index(from_stage)