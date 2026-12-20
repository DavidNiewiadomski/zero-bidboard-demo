from __future__ import annotations

import re
from functools import lru_cache

import redis
from zero_blocks.context import TenantContext

from app.settings import get_settings

_TENANT_KEY = re.compile(r"^[0-9a-f-]{36}:bidding:")


class TenantRedis:
    """Wrapper enforcing `{tenant_id}:bidding:` key prefix."""

    def __init__(self, client, ctx: TenantContext) -> None:
        self._client = client
        self._ctx = ctx

    def _key(self, key: str) -> str:
        if _TENANT_KEY.match(key):
            prefix = f"{self._ctx.tenant_id}:bidding:"
            if not key.startswith(prefix):
                raise ValueError("redis_key_tenant_mismatch")
            return key
        return f"{self._ctx.tenant_id}:bidding:{key}"

    def get(self, key: str) -> str | None:
        return self._client.get(self._key(key))

    def set(self, key: str, value: str, ex: int | None = None) -> None:
        self._client.set(self._key(key), value, ex=ex)


@lru_cache(maxsize=1)
def get_redis() -> redis.Redis:
    return redis.Redis.from_url(get_settings().redis_url, decode_responses=True)