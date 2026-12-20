from __future__ import annotations

from dataclasses import dataclass

from app.api.problem import ProblemError


@dataclass(frozen=True, slots=True)
class FilterSpec:
    field: str
    op: str
    value: str


def parse_filters(raw: str | None, *, allowlist: frozenset[str]) -> list[FilterSpec]:
    if not raw:
        return []
    specs: list[FilterSpec] = []
    for part in raw.split(","):
        part = part.strip()
        if not part:
            continue
        if ":" in part:
            field, value = part.split(":", 1)
            op = "eq"
        elif "__" in part:
            field, value = part.rsplit("__", 1)
            op = "eq"
        else:
            raise ProblemError(
                status=400,
                code="unknown_filter",
                title="Unknown filter",
                detail=f"Malformed filter segment: {part}",
            )
        if field not in allowlist:
            raise ProblemError(
                status=400,
                code="unknown_filter",
                title="Unknown filter",
                detail=f"Filter not allowed: {field}",
            )
        specs.append(FilterSpec(field=field, op=op, value=value))
    return specs


def parse_sort(
    raw: str | None,
    *,
    allowlist: frozenset[str],
    default: str,
) -> list[tuple[str, bool]]:
    if not raw:
        field = default.lstrip("-")
        return [(field, default.startswith("-"))]
    keys: list[tuple[str, bool]] = []
    for key in raw.split(","):
        key = key.strip()
        if not key:
            continue
        descending = key.startswith("-")
        field = key.lstrip("-")
        if field not in allowlist:
            raise ProblemError(
                status=400,
                code="bad_request",
                title="Invalid sort",
                detail=f"Sort field not allowed: {field}",
            )
        keys.append((field, descending))
        if len(keys) > 3:
            raise ProblemError(status=400, code="bad_request", title="Too many sort keys")
    return keys