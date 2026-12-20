from __future__ import annotations

import base64
import hashlib
import hmac
import json
from typing import Any

from app.api.problem import ProblemError


def _sign(secret: str, payload: bytes) -> str:
    digest = hmac.new(secret.encode("utf-8"), payload, hashlib.sha256).digest()
    return base64.urlsafe_b64encode(digest).decode("ascii").rstrip("=")


def encode_cursor(secret: str, *, sort_key: str, last_id: str) -> str:
    raw = json.dumps({"sort": sort_key, "id": last_id}, separators=(",", ":")).encode("utf-8")
    sig = _sign(secret, raw)
    return base64.urlsafe_b64encode(raw + b"." + sig.encode("ascii")).decode("ascii")


def decode_cursor(secret: str, cursor: str) -> dict[str, Any]:
    try:
        blob = base64.urlsafe_b64decode(cursor.encode("ascii"))
        raw, sig = blob.rsplit(b".", 1)
        if not hmac.compare_digest(_sign(secret, raw), sig.decode("ascii")):
            raise ProblemError(status=400, code="invalid_cursor", title="Invalid cursor")
        return json.loads(raw.decode("utf-8"))
    except ProblemError:
        raise
    except Exception as err:
        raise ProblemError(status=400, code="invalid_cursor", title="Invalid cursor") from err