from __future__ import annotations

import logging
from uuid import uuid4

import pytest

from tests.conftest import make_token, provision_tenant_schema


def test_missing_token_returns_401(client) -> None:
    response = client.get("/api/bidding/v1/me/ping")
    assert response.status_code == 401


def test_tenant_header_mismatch_returns_403(client, settings) -> None:
    tenant_id = uuid4()
    token = make_token(
        secret=settings.jwt_secret,
        audience=settings.jwt_audience,
        tenant_id=tenant_id,
    )
    other = uuid4()
    response = client.get(
        "/api/bidding/v1/me/ping",
        headers={"Authorization": f"Bearer {token}", "X-Tenant-ID": str(other)},
    )
    assert response.status_code == 403
    assert response.json()["detail"] == "tenant_mismatch"


def test_valid_jwt_logs_tenant_and_trace_id(
    client, settings, caplog: pytest.LogCaptureFixture
) -> None:
    tenant_id = uuid4()
    provision_tenant_schema(tenant_id)
    trace_id = "trace-test-123"
    token = make_token(
        secret=settings.jwt_secret,
        audience=settings.jwt_audience,
        tenant_id=tenant_id,
    )
    caplog.set_level(logging.INFO)
    response = client.get(
        "/api/bidding/v1/me/ping",
        headers={"Authorization": f"Bearer {token}", "X-Trace-ID": trace_id},
    )
    assert response.status_code == 200
    assert response.json()["tenant_id"] == str(tenant_id)
    combined = " ".join(r.message for r in caplog.records)
    assert str(tenant_id) in combined
    assert trace_id in combined
