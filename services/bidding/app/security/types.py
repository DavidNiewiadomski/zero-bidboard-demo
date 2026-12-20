from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any
from uuid import UUID


@dataclass(frozen=True, slots=True)
class MembershipSnapshot:
    user_id: UUID
    tenant_id: UUID
    roles: tuple[str, ...]
    persona: str
    pricing_access: str  # none | assigned | all
    margin_permission: bool = False
    submit_permission: bool = True
    approval_limit: float | None = None
    estimator_visibility: str = "assigned_plus_triage"
    mfa_verified: bool = False


@dataclass(frozen=True, slots=True)
class ResourceRef:
    type: str
    id: UUID | None = None
    attributes: dict[str, Any] = field(default_factory=dict)


class AuthorizationError(Exception):
    """Maps to identical 404 for forbidden and missing."""

    def __init__(self, action: str, resource_type: str) -> None:
        self.action = action
        self.resource_type = resource_type
        super().__init__("not_found")