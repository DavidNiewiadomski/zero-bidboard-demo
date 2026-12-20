"""Tags sample resource exercises BB-009 framework features."""

from __future__ import annotations

import os
from uuid import uuid4

import psycopg
import pytest

from tests.conftest import make_token, provision_tenant_schema

pytestmark = pytest.mark.integration


def _db_url() -> str:
    return os.getenv("DATABASE_URL", "postgresql://bidding:bidding@localhost:5432/bidding")


def _postgres_up() -> bool:
    try:
        with psycopg.connect(_db_url(), connect_timeout=1):
            return True
    except Exception:
        return False


@pytest.fixture
def tags_auth(client, settings):
    tenant_id = uuid4()
    provision_tenant_schema(tenant_id)
    token = make_token(
        secret=settings.jwt_secret,
        audience=settings.jwt_audience,
        tenant_id=tenant_id,
    )
    headers = {"Authorization": f"Bearer {token}", "X-Tenant-ID": str(tenant_id)}
    return headers


@pytest.mark.skipif(not _postgres_up(), reason="postgres not available")
def test_tag_create_and_idempotent_replay(client, tags_auth) -> None:
    headers = {**tags_auth, "Idempotency-Key": "idem-key-12345678"}
    body = {"name": "Urgent", "color": "#ff0000"}
    r1 = client.post("/api/bidding/v1/tags", json=body, headers=headers)
    assert r1.status_code == 201
    r2 = client.post("/api/bidding/v1/tags", json=body, headers=headers)
    assert r2.status_code == 201
    assert r2.headers.get("Idempotent-Replay") == "true"
    assert r2.json()["id"] == r1.json()["id"]