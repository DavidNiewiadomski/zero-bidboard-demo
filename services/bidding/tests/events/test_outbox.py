"""BB-010 outbox, relay, schema validation, consumer dedupe."""

from __future__ import annotations

import os
from uuid import uuid4

import psycopg
import pytest
from zero_blocks.context import TenantContext

from app.events.consumer import ConsumerBase
from app.events.envelope import CORE_EVENT_TYPES
from app.events.fixtures import sample_payload
from app.events.outbox import write_outbox_event
from app.events.publisher import InMemoryPublisher
from app.events.relay import relay_pending
from app.events.validate import validate_envelope
from app.persistence.database import close_pool, tenant_connection
from tests.conftest import provision_tenant_schema

pytestmark = [pytest.mark.integration, pytest.mark.events]


def _db_url() -> str:
    return os.getenv("DATABASE_URL", "postgresql://bidding:bidding@localhost:5432/bidding")


def _postgres_up() -> bool:
    try:
        with psycopg.connect(_db_url(), connect_timeout=1):
            return True
    except Exception:
        return False


@pytest.fixture
def event_ctx():
    if not _postgres_up():
        pytest.skip("postgres not available")
    tenant_id = uuid4()
    user_id = uuid4()
    provision_tenant_schema(tenant_id, created_by=user_id)
    ctx = TenantContext(
        tenant_id=tenant_id,
        user_id=user_id,
        platform_role="admin",
        trace_id="event-test",
    )
    yield ctx
    close_pool()


@pytest.mark.parametrize("event_type", sorted(CORE_EVENT_TYPES))
def test_core_event_schemas_validate(event_type: str) -> None:
    entity = uuid4()
    from app.events.envelope import build_envelope

    tenant = uuid4()
    user = uuid4()
    envelope = build_envelope(
        event_type=event_type,
        tenant_id=tenant,
        entity_id=entity,
        actor_id=user,
        trace_id="t",
        request_id="t",
        resource_type="opportunity",
        payload=sample_payload(event_type, entity),
    )
    validate_envelope(envelope)


@pytest.mark.skipif(not _postgres_up(), reason="postgres not available")
def test_outbox_commit_then_relay_publishes(event_ctx) -> None:
    entity = uuid4()
    publisher = InMemoryPublisher()
    with tenant_connection(event_ctx) as conn:
        write_outbox_event(
            conn,
            event_ctx,
            event_type="bid.created",
            entity_id=entity,
            resource_type="opportunity",
            payload=sample_payload("bid.created", entity),
        )
    with tenant_connection(event_ctx) as conn:
        pending = conn.execute(
            "SELECT COUNT(*) AS c FROM event_outbox WHERE status = 'pending'",
        ).fetchone()["c"]
        assert int(pending) == 1
        sent = relay_pending(conn, publisher, limit=10)
        assert sent == 1
    assert len(publisher.published) == 1
    assert publisher.published[0]["detail_type"] == "bid.created"


@pytest.mark.skipif(not _postgres_up(), reason="postgres not available")
def test_consumer_dedupes_on_event_id(event_ctx) -> None:
    entity = uuid4()
    from app.events.envelope import build_envelope

    envelope = build_envelope(
        event_type="bid.closed",
        tenant_id=event_ctx.tenant_id,
        entity_id=entity,
        actor_id=event_ctx.user_id,
        trace_id="t",
        request_id="t",
        resource_type="opportunity",
        payload=sample_payload("bid.closed", entity),
    )

    class Counter(ConsumerBase):
        def __init__(self, conn, tenant_id) -> None:
            super().__init__(conn, consumer_name="test", tenant_id=tenant_id)
            self.calls = 0

        def process(self, envelope: dict) -> None:
            self.calls += 1

    with tenant_connection(event_ctx) as conn:
        c = Counter(conn, event_ctx.tenant_id)
        assert c.handle_envelope(envelope) is True
        assert c.handle_envelope(envelope) is False
        assert c.calls == 1