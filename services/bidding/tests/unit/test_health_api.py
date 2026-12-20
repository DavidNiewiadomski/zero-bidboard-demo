from __future__ import annotations

from unittest.mock import patch

from app.health import DependencyStatus


def test_health_live_returns_200(client) -> None:
    assert client.get("/health/live").status_code == 200


def test_health_ready_503_names_postgres(client) -> None:
    """AC-ADM-019 (FR-ADM-022): ready fails when postgres is down."""
    pg_fail = DependencyStatus("postgres", False, "connection refused")
    with patch("app.main.aggregate_ready", return_value=(False, [pg_fail])):
        response = client.get("/health/ready")
    assert response.status_code == 503
    deps = response.json()["dependencies"]
    assert any(d["name"] == "postgres" and not d["ok"] for d in deps)
    assert client.get("/health/live").status_code == 200