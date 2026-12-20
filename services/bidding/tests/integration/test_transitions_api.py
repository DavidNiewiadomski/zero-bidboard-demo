from __future__ import annotations

import json
import os
from uuid import uuid4

import psycopg
import pytest

from app.persistence.database import tenant_schema_name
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
def tenant_ctx(settings):
    tenant_id = uuid4()
    user_id = uuid4()
    provision_tenant_schema(tenant_id)
    token = make_token(
        secret=settings.jwt_secret,
        audience=settings.jwt_audience,
        tenant_id=tenant_id,
        user_id=user_id,
        role="admin",
    )
    return tenant_id, user_id, {
        "Authorization": f"Bearer {token}",
        "X-Tenant-ID": str(tenant_id),
    }


def _create_opp(client, headers) -> str:
    headers = {**headers, "Idempotency-Key": f"opp-{uuid4()}"}
    body = {
        "name": "Gate Test",
        "direction": "bid_out",
        "persona": "general_contractor",
        "source_channel": "manual",
    }
    resp = client.post("/api/bidding/v1/opportunities", json=body, headers=headers)
    assert resp.status_code == 201, resp.text
    return resp.json()["id"]


def _set_stage(
    conn,
    schema: str,
    tenant_id,
    oid: str,
    *,
    stage: str,
    custom_fields: dict | None = None,
) -> None:
    cf = json.dumps(custom_fields or {})
    with conn.cursor() as cur:
        cur.execute(f'SET LOCAL search_path TO "{schema}", bidboard_shared, public')
        cur.execute("SELECT set_config('app.tenant_id', %s, true)", (str(tenant_id),))
        cur.execute(
            """
            UPDATE opportunity
            SET stage = %s, custom_fields = %s::jsonb
            WHERE id = %s::uuid AND tenant_id = %s::uuid
            """,
            (stage, cf, oid, str(tenant_id)),
        )


@pytest.mark.skipif(not _postgres_up(), reason="postgres not available")
def test_ac_lif_002_documents_gate(client, tenant_ctx, settings) -> None:
    tenant_id, _, headers = tenant_ctx
    oid = _create_opp(client, headers)
    schema = tenant_schema_name(str(tenant_id))
    url = os.getenv("DATABASE_URL", "postgresql://bidding:bidding@localhost:5432/bidding")
    with psycopg.connect(url) as conn:
        with conn.transaction():
            _set_stage(conn, schema, tenant_id, oid, stage="kickoff")

    fail = client.post(
        f"/api/bidding/v1/opportunities/{oid}/transition",
        json={
            "to_stage": "estimating",
            "expected_stage": "kickoff",
        },
        headers=headers,
    )
    assert fail.status_code == 409, fail.text
    body = fail.json()
    assert body["code"] == "gate_failed"
    assert any(g["type"] == "documents_present" for g in body["gates"])

    with psycopg.connect(url) as conn:
        with conn.transaction():
            _set_stage(
                conn,
                schema,
                tenant_id,
                oid,
                stage="kickoff",
                custom_fields={"documents_present": True},
            )

    ok = client.post(
        f"/api/bidding/v1/opportunities/{oid}/transition",
        json={
            "to_stage": "estimating",
            "expected_stage": "kickoff",
        },
        headers=headers,
    )
    assert ok.status_code == 200, ok.text
    assert ok.json()["stage"] == "estimating"


@pytest.mark.skipif(not _postgres_up(), reason="postgres not available")
def test_get_gates_dry_run(client, tenant_ctx) -> None:
    _, _, headers = tenant_ctx
    oid = _create_opp(client, headers)
    resp = client.get(f"/api/bidding/v1/opportunities/{oid}/gates", headers=headers)
    assert resp.status_code == 200
    assert resp.json()["stage"] == "inbox"
    assert resp.json()["data"]