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
def auth_headers(settings):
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
    }


@pytest.mark.skipif(not _postgres_up(), reason="postgres not available")
def test_stages_renamable_without_changing_keys(client, auth_headers) -> None:
    listed = client.get("/api/bidding/v1/settings/stages", headers=auth_headers)
    assert listed.status_code == 200
    stages = listed.json()["data"]
    assert len(stages) >= 1
    stage = stages[0]
    patched = client.patch(
        f"/api/bidding/v1/settings/stages/{stage['id']}",
        headers=auth_headers,
        json={"label": "Renamed Label"},
    )
    assert patched.status_code == 200
    assert patched.json()["label"] == "Renamed Label"
    assert patched.json()["stage_key"] == stage["stage_key"]


@pytest.mark.skipif(not _postgres_up(), reason="postgres not available")
def test_rule_profile_crud(client, auth_headers) -> None:
    created = client.post(
        "/api/bidding/v1/settings/rule-profiles",
        headers=auth_headers,
        json={"name": "Public QBS", "owner_type": "public_qbs", "rules": {"cone_of_silence": True}},
    )
    assert created.status_code == 201
    assert created.json()["status"] == "draft"