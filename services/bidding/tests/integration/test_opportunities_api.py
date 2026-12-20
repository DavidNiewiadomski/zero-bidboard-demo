from __future__ import annotations

import os
from uuid import uuid4

import psycopg
import pytest

from tests.conftest import make_token, provision_tenant_schema

pytestmark = pytest.mark.integration


def _postgres_up() -> bool:
    try:
        psycopg.connect(
            os.getenv("DATABASE_URL", "postgresql://bidding:bidding@localhost:5432/bidding"),
            connect_timeout=1,
        )
        return True
    except Exception:
        return False


@pytest.fixture
def headers(settings):
    tenant_id = uuid4()
    provision_tenant_schema(tenant_id)
    token = make_token(
        secret=settings.jwt_secret,
        audience=settings.jwt_audience,
        tenant_id=tenant_id,
        role="admin",
    )
    return {
        "Authorization": f"Bearer {token}",
        "X-Tenant-ID": str(tenant_id),
        "Idempotency-Key": "opp-create-test-key-001",
    }


@pytest.mark.skipif(not _postgres_up(), reason="postgres not available")
def test_create_list_get_opportunity(client, headers) -> None:
    body = {
        "name": "Riverside Medical",
        "direction": "bid_out",
        "persona": "general_contractor",
        "source_channel": "manual",
    }
    created = client.post("/api/bidding/v1/opportunities", json=body, headers=headers)
    assert created.status_code == 201, created.text
    oid = created.json()["id"]
    listed = client.get("/api/bidding/v1/opportunities", headers=headers)
    assert listed.status_code == 200
    assert any(r["id"] == oid for r in listed.json()["data"])
    got = client.get(f"/api/bidding/v1/opportunities/{oid}", headers=headers)
    assert got.status_code == 200
    assert got.json()["name"] == "Riverside Medical"