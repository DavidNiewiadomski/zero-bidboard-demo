from __future__ import annotations

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.api.filtering import parse_filters
from app.api.pagination import decode_cursor, encode_cursor
from app.api.preconditions import assert_row_version, require_version
from app.api.problem import ProblemError, register_problem_handlers


def test_signed_cursor_roundtrip() -> None:
    secret = "test-secret-key-32-bytes-min!!"
    token = encode_cursor(secret, sort_key="name", last_id="alpha")
    payload = decode_cursor(secret, token)
    assert payload == {"sort": "name", "id": "alpha"}


def test_unknown_filter_rejected() -> None:
    with pytest.raises(ProblemError) as exc:
        parse_filters("bogus:1", allowlist=frozenset({"archived"}))
    assert exc.value.code == "unknown_filter"


def test_precondition_required() -> None:
    with pytest.raises(ProblemError) as exc:
        require_version(header=None, body_version=None)
    assert exc.value.status == 428


def test_problem_json_handler() -> None:
    app = FastAPI()
    register_problem_handlers(app)

    @app.get("/boom")
    def boom() -> None:
        raise ProblemError(status=404, code="not_found", title="Not found")

    client = TestClient(app)
    response = client.get("/boom")
    assert response.status_code == 404
    assert response.headers["content-type"].startswith("application/problem+json")
    assert response.json()["code"] == "not_found"


def test_stale_version_maps_to_412() -> None:
    with pytest.raises(ProblemError) as exc:
        assert_row_version(2, 1)
    assert exc.value.status == 412