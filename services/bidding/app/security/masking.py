from __future__ import annotations

from typing import Any

from app.security.types import MembershipSnapshot

PRICING_FIELDS = frozenset(
    {
        "my_value",
        "value_est_low",
        "value_est_high",
        "base_amount",
        "total_with_alts",
        "amount",
        "unit_price",
        "normalized_amount",
        "plug_amount",
        "margin_pct",
        "winning_amount",
    }
)


def can_view_pricing(membership: MembershipSnapshot, *, assigned_user_id: str | None) -> bool:
    if membership.pricing_access == "all":
        return True
    if membership.pricing_access == "assigned":
        if assigned_user_id is None:
            return False
        return str(assigned_user_id) == str(membership.user_id)
    return False


def mask_record(
    membership: MembershipSnapshot,
    record: dict[str, Any],
    *,
    assigned_user_id: str | None = None,
) -> dict[str, Any]:
    if can_view_pricing(membership, assigned_user_id=assigned_user_id):
        return record
    out = dict(record)
    for field in PRICING_FIELDS:
        if field in out and out[field] is not None:
            out[field] = None
            out[f"{field}_pricing_masked"] = True
    if "pricing_masked" not in out and any(k.endswith("_pricing_masked") for k in out):
        out["pricing_masked"] = True
    return out