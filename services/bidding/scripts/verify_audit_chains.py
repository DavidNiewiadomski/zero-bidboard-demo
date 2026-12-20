#!/usr/bin/env python3
"""Nightly-style audit chain verification (bootstrap: single-tenant CLI)."""

from __future__ import annotations

import argparse
import sys
from uuid import UUID

from app.audit.verify import verify_tenant_chain
from app.persistence.database import close_pool, raw_connection
from app.settings import get_settings


def main() -> int:
    parser = argparse.ArgumentParser(description="Verify audit hash chains.")
    parser.add_argument("--tenant-id", required=True, type=UUID)
    args = parser.parse_args()
    get_settings()
    with raw_connection() as conn:
        result = verify_tenant_chain(conn, args.tenant_id)
    close_pool()
    if not result.ok:
        print(
            f"BREAK tenant={args.tenant_id} seq={result.broken_seq} reason={result.reason}",
            file=sys.stderr,
        )
        return 1
    print(f"OK tenant={args.tenant_id} events={result.events_checked}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())