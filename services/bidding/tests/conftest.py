from __future__ import annotations

import os
import subprocess
from datetime import UTC, datetime, timedelta
from pathlib import Path
from uuid import UUID, uuid4

import jwt
import psycopg
import pytest
from fastapi.testclient import TestClient

from app.main import create_app
from app.persistence.database import tenant_schema_name
from app.persistence.tenant_seeds import ensure_org_settings
from app.settings import Settings, get_settings

BIDDING_ROOT = Path(__file__).resolve().parents[1]


@pytest.fixture
def settings(monkeypatch: pytest.MonkeyPatch) -> Settings:
    monkeypatch.setenv("JWT_SECRET", "test-secret")
    monkeypatch.setenv("JWT_AUDIENCE", "bidding-test")
    monkeypatch.setenv(
        "DATABASE_URL",
        os.getenv("DATABASE_URL", "postgresql://bidding:bidding@localhost:5432/bidding"),
    )
    monkeypatch.setenv("REDIS_URL", os.getenv("REDIS_URL", "redis://localhost:6379/0"))
    get_settings.cache_clear()
    return get_settings()


@pytest.fixture
def client(settings: Settings) -> TestClient:
    app = create_app(settings)
    return TestClient(app)


def provision_tenant_schema(
    tenant_id: UUID,
    *,
    bidboard_enabled: bool = True,
    created_by: UUID | None = None,
) -> str:
    schema = tenant_schema_name(str(tenant_id))
    subprocess.run(
        ["uv", "run", "python", "scripts/migrate_tenant.py", "--schema", schema],
        cwd=BIDDING_ROOT,
        check=True,
        capture_output=True,
    )
    url = os.getenv("DATABASE_URL", "postgresql://bidding:bidding@localhost:5432/bidding")
    with psycopg.connect(url) as conn:
        with conn.transaction():
            conn.execute(f'SET LOCAL search_path TO "{schema}", bidboard_shared, public')
            conn.execute("SELECT set_config('app.tenant_id', %s, true)", (str(tenant_id),))
            ensure_org_settings(
                conn,
                tenant_id,
                created_by,
                bidboard_enabled=bidboard_enabled,
            )
    return schema


def make_token(
    *,
    secret: str,
    audience: str,
    tenant_id: UUID | None = None,
    user_id: UUID | None = None,
    role: str = "member",
) -> str:
    now = datetime.now(tz=UTC)
    payload = {
        "sub": str(user_id or uuid4()),
        "tenant_id": str(tenant_id or uuid4()),
        "role": role,
        "aud": audience,
        "exp": now + timedelta(hours=1),
        "iat": now,
    }
    return jwt.encode(payload, secret, algorithm="HS256")
