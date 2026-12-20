from __future__ import annotations

import re
from uuid import UUID

_PREFIX = re.compile(r"^[0-9a-f-]{36}/bidboard/")


def build_object_key(tenant_id: UUID, *parts: str) -> str:
    safe_parts = [p.strip("/") for p in parts if p]
    suffix = "/".join(safe_parts)
    return f"{tenant_id}/bidboard/{suffix}" if suffix else f"{tenant_id}/bidboard/"


def validate_object_key(tenant_id: UUID, key: str) -> str:
    expected = f"{tenant_id}/bidboard/"
    if not key.startswith(expected):
        raise ValueError("s3_key_tenant_escape")
    if ".." in key:
        raise ValueError("s3_key_traversal")
    return key


def assert_key_prefix(tenant_id: UUID, key: str) -> None:
    if not _PREFIX.match(key):
        raise ValueError("s3_key_missing_prefix")
    if not key.startswith(f"{tenant_id}/bidboard/"):
        raise ValueError("s3_key_wrong_tenant")