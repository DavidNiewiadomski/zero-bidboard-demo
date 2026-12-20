from __future__ import annotations

import uuid
from typing import Annotated
from uuid import UUID

import jwt
from fastapi import Depends, Header, HTTPException, Request
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from zero_blocks.context import TenantContext

_bearer = HTTPBearer(auto_error=False)


class AuthSettings:
    """JWT validation settings (Cognito-like claims in bootstrap)."""

    def __init__(
        self,
        *,
        jwt_secret: str,
        jwt_algorithm: str = "HS256",
        jwt_audience: str | None = "bidding-local",
    ) -> None:
        self.jwt_secret = jwt_secret
        self.jwt_algorithm = jwt_algorithm
        self.jwt_audience = jwt_audience


def decode_token(settings: AuthSettings, token: str) -> dict:
    options = {"require": ["exp", "sub", "tenant_id"]}
    return jwt.decode(
        token,
        settings.jwt_secret,
        algorithms=[settings.jwt_algorithm],
        audience=settings.jwt_audience,
        options=options,
    )


async def require_tenant_context(
    request: Request,
    credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(_bearer)],
    x_tenant_id: Annotated[str | None, Header(alias="X-Tenant-ID")] = None,
) -> TenantContext:
    settings: AuthSettings = request.app.state.auth_settings
    if credentials is None or credentials.scheme.lower() != "bearer":
        raise HTTPException(status_code=401, detail="unauthorized")

    try:
        claims = decode_token(settings, credentials.credentials)
    except jwt.PyJWTError as err:
        raise HTTPException(status_code=401, detail="unauthorized") from err

    tenant_raw = claims.get("tenant_id")
    role = str(claims.get("role", "member"))
    sub = claims.get("sub")
    if not tenant_raw or not sub:
        raise HTTPException(status_code=401, detail="unauthorized")

    tenant_id = UUID(str(tenant_raw))
    user_id = UUID(str(sub))

    if x_tenant_id is not None and str(tenant_id) != x_tenant_id:
        logger = request.app.state.logger
        logger.warning(
            "tenant_mismatch",
            extra={
                "event": "security.tenant_mismatch",
                "jwt_tenant_id": str(tenant_id),
                "header_tenant_id": x_tenant_id,
            },
        )
        raise HTTPException(status_code=403, detail="tenant_mismatch")

    trace_id = request.headers.get("X-Trace-ID") or str(uuid.uuid4())
    return TenantContext(
        tenant_id=tenant_id,
        user_id=user_id,
        platform_role=role,
        trace_id=trace_id,
    )