from __future__ import annotations

import hashlib
import json
from datetime import UTC, datetime, timedelta
from typing import Any

from fastapi import Request
from fastapi.responses import JSONResponse
from psycopg import Connection

from app.api.problem import ProblemError


def _hash_key(raw: str) -> str:
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()


def fingerprint_request(request: Request, body: bytes) -> str:
    material = json.dumps(
        {
            "method": request.method,
            "path": request.url.path,
            "body": body.decode("utf-8", "replace"),
        },
        sort_keys=True,
    )
    return hashlib.sha256(material.encode("utf-8")).hexdigest()


def require_idempotency_key(request: Request) -> str:
    key = request.headers.get("Idempotency-Key")
    if not key or len(key) < 8 or len(key) > 128:
        raise ProblemError(
            status=400,
            code="bad_request",
            title="Idempotency-Key required",
            detail="Provide Idempotency-Key between 8 and 128 characters.",
        )
    return key


def idempotency_lookup(
    conn: Connection,
    *,
    tenant_id: str,
    key: str,
    request_hash: str,
) -> dict[str, Any] | None:
    key_hash = _hash_key(key)
    row = conn.execute(
        """
        SELECT response_status, response_body, expires_at
        FROM idempotency_key
        WHERE tenant_id = %s::uuid AND key_hash = %s
        """,
        (tenant_id, key_hash),
    ).fetchone()
    if row is None:
        return None
    if row["expires_at"] <= datetime.now(tz=UTC):
        return None
    body = row["response_body"]
    if isinstance(body, str):
        body = json.loads(body)
    status = int(row["response_status"])
    if status == 0:
        raise ProblemError(status=409, code="request_in_progress", title="Request in progress")
    stored_hash = body.get("request_hash")
    if stored_hash != request_hash:
        raise ProblemError(status=409, code="idempotency_key_reuse", title="Idempotency key reuse")
    return {"response_status": status, "response_body": body}


def idempotency_claim(conn: Connection, *, tenant_id: str, key: str, request_hash: str) -> None:
    key_hash = _hash_key(key)
    expires_at = datetime.now(tz=UTC) + timedelta(hours=24)
    placeholder = json.dumps({"in_progress": True, "request_hash": request_hash})
    conn.execute(
        """
        INSERT INTO idempotency_key (
          tenant_id, key_hash, response_status, response_body, expires_at
        )
        VALUES (%s::uuid, %s, 0, %s::jsonb, %s)
        ON CONFLICT (tenant_id, key_hash) DO NOTHING
        """,
        (tenant_id, key_hash, placeholder, expires_at),
    )


def idempotency_store(
    conn: Connection,
    *,
    tenant_id: str,
    key: str,
    request_hash: str,
    status: int,
    body: dict[str, Any],
) -> None:
    key_hash = _hash_key(key)
    payload = {**body, "request_hash": request_hash}
    conn.execute(
        """
        UPDATE idempotency_key
        SET response_status = %s, response_body = %s::jsonb
        WHERE tenant_id = %s::uuid AND key_hash = %s
        """,
        (status, json.dumps(payload), tenant_id, key_hash),
    )


def replay_response(stored: dict[str, Any]) -> JSONResponse:
    body = stored["response_body"]
    if isinstance(body, str):
        body = json.loads(body)
    body = {k: v for k, v in body.items() if k != "request_hash" and k != "in_progress"}
    return JSONResponse(
        status_code=int(stored["response_status"]),
        content=body,
        headers={"Idempotent-Replay": "true"},
    )