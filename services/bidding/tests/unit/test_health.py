from __future__ import annotations

from unittest.mock import patch

from app.health import DependencyStatus, aggregate_ready


def test_aggregate_ready_fails_when_postgres_down() -> None:
    pg_fail = DependencyStatus("postgres", False, "down")
    with patch("app.health.check_postgres", return_value=pg_fail):
        with patch("app.health.check_redis", return_value=DependencyStatus("redis", True)):
            ok, checks = aggregate_ready(
                database_url="postgresql://invalid",
                redis_url="redis://localhost/0",
                sqs_queue_urls=[],
                require_sqs=False,
            )
    assert ok is False
    assert any(c.name == "postgres" and not c.ok for c in checks)


def test_aggregate_ready_ok_when_deps_up() -> None:
    with patch("app.health.check_postgres", return_value=DependencyStatus("postgres", True)):
        with patch("app.health.check_redis", return_value=DependencyStatus("redis", True)):
            ok, _ = aggregate_ready(
                database_url="postgresql://x",
                redis_url="redis://localhost/0",
                sqs_queue_urls=[],
                require_sqs=False,
            )
    assert ok is True
