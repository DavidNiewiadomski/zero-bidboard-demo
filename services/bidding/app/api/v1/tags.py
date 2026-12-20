from __future__ import annotations

from typing import Annotated, Any
from uuid import UUID

from fastapi import APIRouter, Depends, Header, Query, Request
from pydantic import BaseModel, Field
from zero_blocks.auth import require_tenant_context
from zero_blocks.context import TenantContext

from app.api.filtering import parse_filters
from app.api.idempotency import (
    fingerprint_request,
    idempotency_claim,
    idempotency_lookup,
    idempotency_store,
    replay_response,
    require_idempotency_key,
)
from app.api.pagination import decode_cursor, encode_cursor
from app.api.preconditions import assert_row_version, require_version
from app.api.problem import ProblemError
from app.persistence.database import tenant_connection
from app.repositories.tag_repository import TagRepository
from app.settings import get_settings

router = APIRouter(prefix="/tags", tags=["tags"])
TenantDep = Annotated[TenantContext, Depends(require_tenant_context)]
TAG_FILTERS = frozenset({"archived", "name"})


class TagCreate(BaseModel):
    name: str = Field(min_length=1, max_length=120)
    color: str | None = None


class TagPatch(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=120)
    color: str | None = None
    row_version: int | None = None


def _serialize_tag(row: dict[str, Any], fields: set[str] | None) -> dict[str, Any]:
    data = {
        "id": str(row["id"]),
        "name": row["name"],
        "color": row["color"],
        "archived": row["archived"],
        "row_version": row["row_version"],
        "created_at": row["created_at"].isoformat(),
        "updated_at": row["updated_at"].isoformat(),
    }
    if fields:
        return {k: v for k, v in data.items() if k in fields}
    return data


@router.get("")
def list_tags(
    ctx: TenantDep,
    cursor: Annotated[str | None, Query()] = None,
    limit: Annotated[int, Query(ge=1, le=100)] = 50,
    filter: Annotated[str | None, Query(alias="filter")] = None,
    fields: Annotated[str | None, Query()] = None,
) -> dict:
    field_set = {f.strip() for f in fields.split(",")} if fields else None
    filters = parse_filters(filter, allowlist=TAG_FILTERS)
    archived: bool | None = None
    for spec in filters:
        if spec.field == "archived":
            archived = spec.value.lower() in ("true", "1", "yes")
    after_name = None
    if cursor:
        decoded = decode_cursor(get_settings().jwt_secret, cursor=cursor)
        after_name = decoded.get("id")
    with tenant_connection(ctx) as conn:
        rows = TagRepository(conn).list_tags(
            ctx.tenant_id,
            archived=archived,
            limit=limit + 1,
            after_name=after_name,
        )
    has_more = len(rows) > limit
    page = rows[:limit]
    next_cursor = None
    if has_more and page:
        next_cursor = encode_cursor(
            get_settings().jwt_secret,
            sort_key="name",
            last_id=page[-1]["name"],
        )
    selected = [_serialize_tag(r, field_set) for r in page]
    return {"data": selected, "next_cursor": next_cursor}


@router.post("", status_code=201)
async def create_tag(
    request: Request,
    ctx: TenantDep,
    payload: TagCreate,
    idempotency_key: Annotated[str | None, Header(alias="Idempotency-Key")] = None,
) -> dict:
    body = await request.body()
    key = idempotency_key or require_idempotency_key(request)
    fp = fingerprint_request(request, body)
    with tenant_connection(ctx) as conn:
        stored = idempotency_lookup(conn, tenant_id=str(ctx.tenant_id), key=key, request_hash=fp)
        if stored:
            return replay_response(stored)
        idempotency_claim(conn, tenant_id=str(ctx.tenant_id), key=key, request_hash=fp)
        row = TagRepository(conn).create_tag(
            ctx.tenant_id,
            ctx.user_id,
            name=payload.name,
            color=payload.color,
        )
        response = _serialize_tag(row, None)
        idempotency_store(
            conn,
            tenant_id=str(ctx.tenant_id),
            key=key,
            request_hash=fp,
            status=201,
            body=response,
        )
    return response


@router.patch("/{tag_id}")
def patch_tag(
    ctx: TenantDep,
    tag_id: UUID,
    payload: TagPatch,
    if_match: Annotated[str | None, Header(alias="If-Match")] = None,
) -> dict:
    version = require_version(header=if_match, body_version=payload.row_version)
    with tenant_connection(ctx) as conn:
        repo = TagRepository(conn)
        current = repo.get_tag(ctx.tenant_id, tag_id)
        if current is None:
            raise ProblemError(status=404, code="not_found", title="Not found")
        assert_row_version(int(current["row_version"]), version)
        try:
            row = repo.update_tag(
                ctx.tenant_id,
                tag_id,
                name=payload.name,
                color=payload.color,
                expected_version=version,
            )
        except ValueError as err:
            if str(err) == "stale_version":
                raise ProblemError(
                    status=409,
                    code="stale_version",
                    title="Stale version",
                    extra={"current_row_version": int(current["row_version"])},
                ) from err
            raise
    return _serialize_tag(row, None)