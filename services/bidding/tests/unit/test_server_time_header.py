from __future__ import annotations


def test_server_time_header_on_api(client) -> None:
    response = client.get("/health/live")
    assert response.status_code == 200
    assert "Server-Time" in response.headers