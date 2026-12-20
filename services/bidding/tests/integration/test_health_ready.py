from __future__ import annotations

import os

import psycopg
import pytest
from fastapi.testclient import TestClient

from app.main import create_app
from app.settings import Settings

pytestmark = pytest.mark.integration


def _deps_available() -> bool:
    url = os.getenv("DATABASE_URL", "postgresql://bidding:bidding@localhost:5432/bidding")
    redis_url = os.getenv("REDIS_URL", "redis://localhost:6379/0")
    try:
        with psycopg.connect(url, connect_timeout=1):
            pass
        import redis

        redis.Redis.from_url(redis_url, socket_connect_timeout=1).ping()
        return True
    except Exception:
        return False


@pytest.fixture
def live_settings(monkeypatch: pytest.MonkeyPatch) -> Settings:
    from app.settings import get_settings

    monkeypatch.setenv("JWT_SECRET", "test-secret")
    get_settings.cache_clear()
    return get_settings()


@pytest.fixture
def live_client(live_settings: Settings) -> TestClient:
    return TestClient(create_app(live_settings))


@pytest.mark.skipif(not _deps_available(), reason="postgres/redis not running")
def test_health_live_always_200(live_client: TestClient) -> None:
    assert live_client.get("/health/live").status_code == 200


@pytest.mark.skipif(not _deps_available(), reason="postgres/redis not running")
def test_health_ready_200_when_deps_up(live_client: TestClient) -> None:
    response = live_client.get("/health/ready")
    assert response.status_code == 200
    assert response.json()["status"] == "ok"


@pytest.mark.skipif(not _deps_available(), reason="postgres/redis not running")
def test_health_ready_503_when_postgres_unreachable(live_settings: Settings) -> None:
    bad = Settings(
        environment=live_settings.environment,
        jwt_secret=live_settings.jwt_secret,
        jwt_audience=live_settings.jwt_audience,
        database_url="postgresql://bidding:bidding@127.0.0.1:1/nope",
        redis_url=live_settings.redis_url,
    )
    client = TestClient(create_app(bad))
    response = client.get("/health/ready")
    assert response.status_code == 503
    body = response.json()
    assert body["status"] == "unavailable"
    assert any(d["name"] == "postgres" and not d["ok"] for d in body["dependencies"])
