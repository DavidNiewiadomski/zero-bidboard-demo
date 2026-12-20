from __future__ import annotations

from app.api.problem import ProblemError


def parse_if_match(header: str | None) -> int | None:
    if header is None:
        return None
    value = header.strip()
    if value.startswith('W/"') and value.endswith('"'):
        value = value[3:-1]
    if ":" in value:
        _, version = value.split(":", 1)
        return int(version)
    return int(value)


def require_version(*, header: str | None, body_version: int | None) -> int:
    from_header = parse_if_match(header)
    version = from_header if from_header is not None else body_version
    if version is None:
        raise ProblemError(
            status=428,
            code="precondition_required",
            title="Precondition required",
            detail="Provide If-Match or row_version.",
        )
    return version


def assert_row_version(current: int, expected: int) -> None:
    if current != expected:
        raise ProblemError(
            status=412,
            code="precondition_failed",
            title="Precondition failed",
            detail=f"Expected row_version {expected}, found {current}.",
            extra={"current_row_version": current},
        )