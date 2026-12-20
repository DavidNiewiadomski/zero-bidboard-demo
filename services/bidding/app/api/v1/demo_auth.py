"""Local-only demo login tokens (ENVIRONMENT=local)."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from uuid import UUID

import jwt
from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field

from app.persistence.demo_tenants import DELTA, KEYSTONE
from app.settings import get_settings

router = APIRouter(prefix="/demo", tags=["demo"])

PRESETS: dict[str, tuple[UUID, UUID, str]] = {
    "delta_sub": (DELTA.tenant_id, DELTA.users[1].user_id, "Delta Mechanical (sub)"),
    "keystone_gc": (KEYSTONE.tenant_id, KEYSTONE.users[2].user_id, "Keystone Builders (GC)"),
}


class DemoLoginBody(BaseModel):
    preset: str = Field(pattern="^(delta_sub|keystone_gc)$")


@router.post("/login")
def demo_login(body: DemoLoginBody) -> dict:
    settings = get_settings()
    if settings.environment not in ("local", "dev", "preview"):
        raise HTTPException(status_code=404, detail="not available")
    tenant_id, user_id, label = PRESETS[body.preset]
    now = datetime.now(tz=UTC)
    claims = {
        "sub": str(user_id),
        "tenant_id": str(tenant_id),
        "role": "admin",
        "aud": settings.jwt_audience,
        "iat": now,
        "exp": now + timedelta(hours=24),
    }
    token = jwt.encode(claims, settings.jwt_secret, algorithm="HS256")
    return {
        "token": token,
        "tenant_id": str(tenant_id),
        "user_id": str(user_id),
        "label": label,
        "preset": body.preset,
    }