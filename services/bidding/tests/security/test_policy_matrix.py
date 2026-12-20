from __future__ import annotations

import uuid

import pytest

from app.security.policy import authorize, load_matrix
from app.security.types import AuthorizationError, MembershipSnapshot, ResourceRef

pytestmark = pytest.mark.security


def _member(roles: tuple[str, ...], **kwargs) -> MembershipSnapshot:
    return MembershipSnapshot(
        user_id=uuid.uuid4(),
        tenant_id=uuid.uuid4(),
        roles=roles,
        persona="general_contractor",
        pricing_access=kwargs.get("pricing_access", "none"),
        margin_permission=kwargs.get("margin_permission", False),
        estimator_visibility=kwargs.get("estimator_visibility", "assigned_plus_triage"),
    )


def test_matrix_yaml_covers_all_declared_roles() -> None:
    matrix = load_matrix()
    declared = set(matrix["roles"])
    for resource, actions in matrix["resources"].items():
        for action, cells in actions.items():
            for role in cells:
                assert role in declared, f"{resource}.{action} unknown role {role}"


def test_table_driven_opportunity_read_matrix() -> None:
    matrix = load_matrix()
    cells = matrix["resources"]["opportunity"]["read"]
    other_user = uuid.uuid4()
    for role, decision in cells.items():
        m = _member((role,))
        if decision == "deny":
            resource = ResourceRef(
                type="opportunity",
                id=uuid.uuid4(),
                attributes={"assigned_user_id": str(other_user), "stage": "estimating"},
            )
            with pytest.raises(AuthorizationError):
                authorize(m, "read", resource)
            continue
        if decision in ("allow",):
            resource = ResourceRef(
                type="opportunity",
                id=uuid.uuid4(),
                attributes={"stage": "estimating"},
            )
            authorize(m, "read", resource)
            continue
        if decision == "assigned":
            resource = ResourceRef(
                type="opportunity",
                id=uuid.uuid4(),
                attributes={"assigned_user_id": str(m.user_id), "stage": "estimating"},
            )
            authorize(m, "read", resource)
            continue
        if decision == "assigned_or_triage":
            resource = ResourceRef(
                type="opportunity",
                id=uuid.uuid4(),
                attributes={"assigned_user_id": str(m.user_id), "stage": "estimating"},
            )
            authorize(m, "read", resource)
            inbox = ResourceRef(
                type="opportunity",
                id=uuid.uuid4(),
                attributes={"assigned_user_id": str(other_user), "stage": "inbox"},
            )
            authorize(m, "read", inbox)
            continue
        raise AssertionError(f"unknown decision {decision}")


def test_estimator_cannot_delete_opportunity() -> None:
    m = _member(("estimator",))
    resource = ResourceRef(
        type="opportunity",
        id=uuid.uuid4(),
        attributes={"assigned_user_id": str(m.user_id)},
    )
    authorize(m, "read", resource)
    with pytest.raises(AuthorizationError):
        authorize(m, "delete", resource)