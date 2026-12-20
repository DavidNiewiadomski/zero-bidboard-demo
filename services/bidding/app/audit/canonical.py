from __future__ import annotations

import hashlib
import json
from datetime import datetime
from typing import Any
from uuid import UUID

GENESIS_PREV_HASH = "0" * 64
_HASH_FIELDS_EXCLUDED = frozenset({"prev_hash", "entry_hash"})


def _json_default(value: Any) -> str:
    if isinstance(value, datetime):
        return value.isoformat()
    if isinstance(value, UUID):
        return str(value)
    raise TypeError(f"not JSON serializable: {type(value)!r}")


def canonical_json(row: dict[str, Any]) -> str:
    payload = {k: row[k] for k in sorted(row) if k not in _HASH_FIELDS_EXCLUDED}
    return json.dumps(payload, sort_keys=True, separators=(",", ":"), default=_json_default)


def compute_entry_hash(prev_hash: str, row_without_hashes: dict[str, Any]) -> str:
    material = prev_hash + canonical_json(row_without_hashes)
    return hashlib.sha256(material.encode("utf-8")).hexdigest()