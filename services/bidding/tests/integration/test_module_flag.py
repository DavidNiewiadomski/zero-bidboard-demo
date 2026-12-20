"""BB-004 / AC-ADM-018 module feature flag."""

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


@pytest.mark.skipif(not _postgres_up(), reason="postgres not available")
def test_disabled_tenant_gets_404_on_bidding_api(client, settings) -> None:
    tenant_id = uuid4()
    provision_tenant_schema(tenant_id, bidboard_enabled=False)
    token = make_token(
        secret=settings.jwt_secret,
        audience=settings.jwt_audience,
        tenant_id=tenant_id,
        role="admin",
    )
    headers = {"Authorization": f"Bearer {token}", "X-Tenant-ID": str(tenant_id)}
    resp = client.get("/api/bidding/v1/opportunities", headers=headers)
    assert resp.status_code == 404
    assert resp.json()["code"] == "module_disabled"


@pytest.mark.skipif(not _postgres_up(), reason="postgres not available")
def test_enabled_tenant_lists_module_and_api(client, settings) -> None:
    tenant_id = uuid4()
    provision_tenant_schema(tenant_id, bidboard_enabled=True)
    token = make_token(
        secret=settings.jwt_secret,
        audience=settings.jwt_audience,
        tenant_id=tenant_id,
        role="admin",
    )
    headers = {"Authorization": f"Bearer {token}", "X-Tenant-ID": str(tenant_id)}
    modules = client.get("/api/bidding/v1/me/modules", headers=headers)
    assert modules.status_code == 200
    slugs = [m["slug"] for m in modules.json()["modules"]]
    assert "bidboard" in slugs
    listed = client.get("/api/bidding/v1/opportunities", headers=headers)
    assert listed.status_code == 200