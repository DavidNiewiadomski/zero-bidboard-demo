from __future__ import annotations

from typing import Any
from uuid import uuid4

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException as StarletteHTTPException


class ProblemError(Exception):
    """Domain error mapped to RFC 9457 problem+json."""

    def __init__(
        self,
        *,
        status: int,
        code: str,
        title: str,
        detail: str | None = None,
        errors: list[dict[str, Any]] | None = None,
        extra: dict[str, Any] | None = None,
    ) -> None:
        self.status = status
        self.code = code
        self.title = title
        self.detail = detail
        self.errors = errors or []
        self.extra = extra or {}
        super().__init__(detail or title)


def problem_response(
    request: Request,
    *,
    status: int,
    code: str,
    title: str,
    detail: str | None = None,
    errors: list[dict[str, Any]] | None = None,
    extra: dict[str, Any] | None = None,
) -> JSONResponse:
    request_id = request.headers.get("X-Request-ID") or str(uuid4())
    body: dict[str, Any] = {
        "type": f"urn:zero:bidding:error:{code}",
        "title": title,
        "status": status,
        "code": code,
        "instance": str(request.url.path),
        "request_id": request_id,
    }
    if detail:
        body["detail"] = detail
    if errors:
        body["errors"] = errors
    body.update(extra or {})
    return JSONResponse(status_code=status, content=body, media_type="application/problem+json")


def register_problem_handlers(app: FastAPI) -> None:
    @app.exception_handler(ProblemError)
    async def _problem_handler(request: Request, exc: ProblemError) -> JSONResponse:
        return problem_response(
            request,
            status=exc.status,
            code=exc.code,
            title=exc.title,
            detail=exc.detail,
            errors=exc.errors,
            extra=exc.extra,
        )

    @app.exception_handler(StarletteHTTPException)
    async def _http_handler(request: Request, exc: StarletteHTTPException) -> JSONResponse:
        if exc.status_code == 401:
            code, title = "unauthenticated", "Unauthenticated"
        elif exc.status_code == 403:
            code, title = "forbidden", "Forbidden"
        else:
            code, title = "bad_request", "Request error"
        detail = exc.detail if isinstance(exc.detail, str) else str(exc.detail)
        return problem_response(
            request,
            status=exc.status_code,
            code=code,
            title=title,
            detail=detail,
        )

    @app.exception_handler(RequestValidationError)
    async def _validation_handler(request: Request, exc: RequestValidationError) -> JSONResponse:
        errors = [
            {
                "field": ".".join(str(p) for p in err.get("loc", ())),
                "code": "invalid",
                "message": err.get("msg", "invalid"),
            }
            for err in exc.errors()
        ]
        return problem_response(
            request,
            status=422,
            code="validation_error",
            title="Validation failed",
            detail="One or more fields are invalid.",
            errors=errors,
        )