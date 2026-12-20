#!/usr/bin/env python3
"""Reject destructive Alembic operations unless revision metadata marks contract step."""

from __future__ import annotations

import re
import sys
from pathlib import Path

FORBIDDEN = re.compile(
    r"\b(DROP\s+COLUMN|RENAME\s+COLUMN|ALTER\s+COLUMN\s+.+TYPE)\b",
    re.IGNORECASE,
)

CONTRACT_MARK = re.compile(r"contract\s*:\s*true", re.IGNORECASE)


def lint_file(path: Path) -> list[str]:
    text = path.read_text(encoding="utf-8")
    if not FORBIDDEN.search(text):
        return []
    if CONTRACT_MARK.search(text):
        return []
    return [f"{path}: destructive SQL without contract: true metadata"]


def main(argv: list[str] | None = None) -> int:
    root = Path(__file__).resolve().parents[1] / "migrations" / "versions"
    errors: list[str] = []
    if not root.is_dir():
        return 0
    for path in sorted(root.glob("*.py")):
        errors.extend(lint_file(path))
    extra = [Path(p) for p in (argv or [])[1:]]
    for path in extra:
        if path.is_file():
            errors.extend(lint_file(path))
    for err in errors:
        print(err, file=sys.stderr)
    return 1 if errors else 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))