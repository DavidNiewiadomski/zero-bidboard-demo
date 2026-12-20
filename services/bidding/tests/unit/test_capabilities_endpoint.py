from __future__ import annotations

from uuid import uuid4

from tests.conftest import make_token, provision_tenant_schema


def test_capabilities_endpoint(client, settings) -> None:
    tenant_id = uuid4()
    provision_tenant_schema(tenant_id)
    token = make_token(
        secret=settings.jwt_secret,
        audience=settings.jwt_audience,
        tenant_id=tenant_id,
    )
    response = client.get(
        "/api/bidding/v1/me/capabilities",
        headers={"Authorization": f"Bearer {token}", "X-Tenant-ID": str(tenant_id)},
    )
    assert response.status_code == 200
    caps = response.json()["capabilities"]
    assert "opportunity:read" in caps