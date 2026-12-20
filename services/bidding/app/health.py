from __future__ import annotations

from dataclasses import dataclass

import psycopg
import redis


@dataclass
class DependencyStatus:
    name: str
    ok: bool
    detail: str | None = None


def check_postgres(database_url: str) -> DependencyStatus:
    try:
        with psycopg.connect(database_url, connect_timeout=2) as conn:
            conn.execute("SELECT 1")
        return DependencyStatus("postgres", True)
    except Exception as exc:  # noqa: BLE001 — health surface
        return DependencyStatus("postgres", False, str(exc))


def check_redis(redis_url: str) -> DependencyStatus:
    try:
        client = redis.Redis.from_url(redis_url, socket_connect_timeout=2)
        client.ping()
        return DependencyStatus("redis", True)
    except Exception as exc:  # noqa: BLE001
        return DependencyStatus("redis", False, str(exc))


def check_sqs_queues(queue_urls: list[str]) -> list[DependencyStatus]:
    # Bootstrap stub: queues not required until localstack in BB-003.
    if not queue_urls:
        return [DependencyStatus("sqs", True, "no_queues_configured")]
    return [DependencyStatus("sqs", False, "sqs_check_not_implemented_bootstrap")]


def aggregate_ready(
    *,
    database_url: str,
    redis_url: str,
    sqs_queue_urls: list[str],
    require_sqs: bool,
) -> tuple[bool, list[DependencyStatus]]:
    checks = [
        check_postgres(database_url),
        check_redis(redis_url),
    ]
    sqs_checks = check_sqs_queues(sqs_queue_urls)
    if require_sqs and sqs_queue_urls:
        checks.extend(sqs_checks)
    elif not require_sqs:
        pass  # skip failing stub when SQS optional
    ok = all(c.ok for c in checks)
    return ok, checks
