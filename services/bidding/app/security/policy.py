from __future__ import annotations

from pathlib import Path
from typing import Any

import yaml

from app.security.types import AuthorizationError, MembershipSnapshot, ResourceRef

_MATRIX_PATH = Path(__file__).with_name("permission_matrix.yaml")
_MATRIX: dict[str, Any] | None = None


def load_matrix() -> dict[str, Any]:
    global _MATRIX
    if _MATRIX is None:
        _MATRIX = yaml.safe_load(_MATRIX_PATH.read_text(encoding="utf-8"))
    return _MATRIX


def authorize(
    membership: MembershipSnapshot,
    action: str,
    resource: ResourceRef,
) -> None:
    """Single choke point. Deny by default; raises AuthorizationError (404)."""
    matrix = load_matrix()
    resource_rules = matrix.get("resources", {}).get(resource.type, {})
    action_rules = resource_rules.get(action)
    if not action_rules:
        raise AuthorizationError(action, resource.type)

    for role in membership.roles:
        decision = action_rules.get(role, "deny")
        if _eval_decision(decision, membership, resource):
            return
    raise AuthorizationError(action, resource.type)


def _eval_decision(decision: str, membership: MembershipSnapshot, resource: ResourceRef) -> bool:
    if decision == "allow":
        return True
    if decision == "deny":
        return False
    if decision == "assigned":
        return _is_assigned(membership, resource)
    if decision == "assigned_or_triage":
        if resource.attributes.get("stage") == "inbox":
            return True
        return _is_assigned(membership, resource)
    return False


def _is_assigned(membership: MembershipSnapshot, resource: ResourceRef) -> bool:
    assignee = resource.attributes.get("assigned_user_id")
    if assignee is None:
        return membership.estimator_visibility == "all"
    return str(assignee) == str(membership.user_id)


def default_membership_for_platform_role(
    *,
    user_id,
    tenant_id,
    platform_role: str,
) -> MembershipSnapshot:
    if platform_role == "admin":
        roles = ("owner_admin",)
        pricing_access = "all"
        margin_permission = True
    else:
        roles = ("estimator",)
        pricing_access = "assigned"
        margin_permission = False
    return MembershipSnapshot(
        user_id=user_id,
        tenant_id=tenant_id,
        roles=roles,
        persona="general_contractor",
        pricing_access=pricing_access,
        margin_permission=margin_permission,
    )