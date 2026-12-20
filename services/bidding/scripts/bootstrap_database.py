#!/usr/bin/env python3
"""One-time database bootstrap (extensions + bidboard_shared stub)."""

from __future__ import annotations

import os
from pathlib import Path

import psycopg

SQL_DIR = Path(__file__).resolve().parents[1] / "migrations/sql"
SHARED_SQL = (
    (SQL_DIR / "0000_database_shared_stub.sql").read_text(encoding="utf-8")
    + "\n"
    + (SQL_DIR / "0013_bidboard_shared.sql").read_text(encoding="utf-8")
)


def main() -> None:
    url = os.environ.get("DATABASE_URL", "postgresql://bidding:bidding@localhost:5432/bidding")
    with psycopg.connect(url, autocommit=True) as conn:
        conn.execute(SHARED_SQL)
    print("database bootstrap complete")


if __name__ == "__main__":
    main()