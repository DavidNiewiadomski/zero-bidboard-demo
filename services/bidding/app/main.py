from __future__ import annotations

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import Depends, FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from zero_blocks.auth import AuthSettings
from zero_blocks.logging import get_logger, setup_logging

from app.api.middleware import RateLimitMiddleware, ServerTimeMiddleware
from app.api.problem import register_problem_handlers
from app.api.v1.audit import router as audit_router
from app.api.v1.me import router as me_router
from app.api.v1.opportunities import router as opportunities_router
from app.api.v1.router import router as v1_router
from app.api.v1.settings import router as settings_router
from app.api.v1.tags import router as tags_router
from app.api.v1.modules import router as modules_router
from app.api.v1.demo_auth import router as demo_auth_router
from app.health import aggregate_ready
from app.security.module_enabled import require_bidboard_module
from app.settings import Settings, get_settings


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    settings: Settings = app.state.settings
    setup_logging()
    app.state.logger = get_logger("bidding")
    app.state.auth_settings = AuthSettings(
        jwt_secret=settings.jwt_secret,
        jwt_audience=settings.jwt_audience,
    )
    yield


def create_app(settings: Settings | None = None) -> FastAPI:
    settings = settings or get_settings()
    app = FastAPI(
        title="bidding",
        version="0.1.0",
        lifespan=lifespan,
        openapi_url="/api/bidding/openapi.json",
        docs_url="/api/bidding/docs",
    )
    register_problem_handlers(app)
    if settings.environment in ("local", "dev", "preview"):
        app.add_middleware(
            CORSMiddleware,
            allow_origins=["*"],
            allow_credentials=True,
            allow_methods=["*"],
            allow_headers=["*"],
        )
    app.add_middleware(ServerTimeMiddleware)
    app.add_middleware(RateLimitMiddleware)
    app.state.settings = settings
    setup_logging()
    app.state.logger = get_logger("bidding")
    app.state.auth_settings = AuthSettings(
        jwt_secret=settings.jwt_secret,
        jwt_audience=settings.jwt_audience,
    )

    @app.get("/health/live")
    async def health_live() -> dict[str, str]:
        return {"status": "ok"}

    @app.get("/health/ready")
    async def health_ready() -> dict:
        ok, checks = aggregate_ready(
            database_url=settings.database_url,
            redis_url=settings.redis_url,
            sqs_queue_urls=settings.sqs_queue_urls,
            require_sqs=settings.readiness_require_sqs,
        )
        body = {
            "status": "ok" if ok else "unavailable",
            "dependencies": [{"name": c.name, "ok": c.ok, "detail": c.detail} for c in checks],
        }
        if not ok:
            return JSONResponse(status_code=503, content=body)
        return body

    if settings.environment in ("local", "dev", "preview"):
        app.include_router(demo_auth_router, prefix="/api/bidding/v1")
    module_gate = [Depends(require_bidboard_module)]
    app.include_router(v1_router, prefix="/api/bidding", dependencies=module_gate)
    app.include_router(me_router, prefix="/api/bidding/v1", dependencies=module_gate)
    app.include_router(modules_router, prefix="/api/bidding/v1", dependencies=module_gate)
    app.include_router(audit_router, prefix="/api/bidding/v1", dependencies=module_gate)
    app.include_router(tags_router, prefix="/api/bidding/v1", dependencies=module_gate)
    app.include_router(settings_router, prefix="/api/bidding/v1", dependencies=module_gate)
    app.include_router(opportunities_router, prefix="/api/bidding/v1", dependencies=module_gate)
    return app


app = create_app()
