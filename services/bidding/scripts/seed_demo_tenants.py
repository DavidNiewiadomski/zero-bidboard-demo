#!/usr/bin/env python3
"""BB-015: seed fictional demo tenants for local dev and E2E (spec §19.12)."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from app.persistence.demo_tenants import DELTA, KEYSTONE, assert_seed_environment, run_seed  # noqa: E402


def main() -> int:
    parser = argparse.ArgumentParser(description="Seed demo tenants (local/dev only)")
    parser.add_argument(
        "--freeze-date",
        help="ISO date for deterministic due dates (e.g. 2026-06-01)",
    )
    parser.add_argument("--json", action="store_true", help="Print tenant ids as JSON")
    args = parser.parse_args()
    try:
        assert_seed_environment()
    except RuntimeError as exc:
        print(str(exc), file=sys.stderr)
        return 2
    result = run_seed(freeze_date=args.freeze_date)
    if args.json:
        payload = {
            "tenants": {
                "delta_mechanical": {
                    "tenant_id": str(DELTA.tenant_id),
                    "schema": result["delta-mechanical"],
                    "admin_user": str(DELTA.users[2].user_id if len(DELTA.users) > 2 else DELTA.users[0].user_id),
                },
                "keystone_builders": {
                    "tenant_id": str(KEYSTONE.tenant_id),
                    "schema": result["keystone-builders"],
                },
            },
            "iso_markers": {k: v for k, v in result.items() if k.startswith("iso-")},
        }
        print(json.dumps(payload, indent=2))
    else:
        print("seed_demo_tenants complete")
        for slug, schema in sorted((k, v) for k, v in result.items() if "tenant_" in v):
            print(f"  {slug}: {schema}")
        print(f"  delta tenant_id={DELTA.tenant_id}")
        print(f"  keystone tenant_id={KEYSTONE.tenant_id}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())