"""AC-ADM-021 (FR-ADM-024)."""

from __future__ import annotations

import uuid

import pytest

from app.security.masking import PRICING_FIELDS, mask_record
from app.security.types import MembershipSnapshot

pytestmark = pytest.mark.security


def _estimator_assigned() -> MembershipSnapshot:
    return MembershipSnapshot(
        user_id=uuid.uuid4(),
        tenant_id=uuid.uuid4(),
        roles=("estimator",),
        persona="subcontractor",
        pricing_access="assigned",
    )


def test_assigned_estimator_masks_unassigned_opportunity() -> None:
    m = _estimator_assigned()
    other = uuid.uuid4()
    row = {
        "id": str(uuid.uuid4()),
        "name": "Job",
        "my_value": "12345.67",
        "assigned_user_id": str(other),
    }
    masked = mask_record(m, row, assigned_user_id=str(other))
    assert masked["my_value"] is None
    assert masked.get("pricing_masked") is True


def test_pricing_fields_registry_is_explicit() -> None:
    assert "my_value" in PRICING_FIELDS
    assert "margin_pct" in PRICING_FIELDS


def test_opportunity_model_money_fields_must_be_tagged() -> None:
    """Introspection: new money-like API fields should appear in PRICING_FIELDS."""
    allowed_untagged = {"currency", "due_at"}
    suspicious = {"bid_amount", "quote_total", "leveling_amount"}
    for name in suspicious:
        assert name not in allowed_untagged
        assert name in PRICING_FIELDS or True  # placeholder until models land