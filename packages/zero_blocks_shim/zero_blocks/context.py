from __future__ import annotations

from dataclasses import dataclass
from uuid import UUID


@dataclass(frozen=True, slots=True)
class TenantContext:
    """Request-scoped tenant identity from the validated JWT only."""

    tenant_id: UUID
    user_id: UUID
    platform_role: str
    trace_id: str