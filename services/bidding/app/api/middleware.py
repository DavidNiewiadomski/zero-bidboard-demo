from __future__ import annotations

import time
from collections.abc import Callable

from fastapi import Request, Response
from starlette.middleware.base import BaseHTTPMiddleware

from app.api.problem import problem_response
from app.persistence.redis_client import get_redis


class ServerTimeMiddleware(BaseHTTPMiddleware):
    async def dispatch(self, request: Request, call_next: Callable) -> Response:
        response = await call_next(request)
        response.headers["Server-Time"] = time.strftime(
            "%Y-%m-%dT%H:%M:%SZ",
            time.gmtime(),
        )
        return response


class RateLimitMiddleware(BaseHTTPMiddleware):
    """Redis token bucket (read class defaults)."""

    def __init__(self, app, *, limit_per_minute: int = 600) -> None:
        super().__init__(app)
        self.limit = limit_per_minute

    async def dispatch(self, request: Request, call_next: Callable) -> Response:
        if not request.url.path.startswith("/api/bidding/v1"):
            return await call_next(request)
        tenant = request.headers.get("X-Tenant-ID") or "anon"
        bucket = f"{tenant}:bidding:rl:read:{tenant}"
        try:
            redis = get_redis()
            count = redis.incr(bucket)
            if count == 1:
                redis.expire(bucket, 60)
            if count > self.limit:
                return problem_response(
                    request,
                    status=429,
                    code="rate_limited",
                    title="Rate limited",
                )
        except Exception:
            pass
        return await call_next(request)