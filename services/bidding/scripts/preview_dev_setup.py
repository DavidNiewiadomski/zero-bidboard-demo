#!/usr/bin/env python3
"""Bootstrap DB + migrate fixed dev tenant schema for local preview."""

from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path
from uuid import UUID

import psycopg

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from app.persistence.tenant_seeds import ensure_org_settings  # noqa: E402

DEV_TENANT_ID = UUID("00000000-0000-4000-8000-000000000001")
DEV_USER_ID = UUID("00000000-0000-4000-8000-000000000002")


def tenant_schema_name(tenant_id: str) -> str:
    safe = tenant_id.replace("-", "")
    return f"tenant_{safe[:32]}"


def main() -> int:
    url = os.environ.get("DATABASE_URL", "postgresql://bidding:bidding@localhost:5432/bidding")
    schema = tenant_schema_name(str(DEV_TENANT_ID))
    print(f"DATABASE_URL={url}")
    print(f"DEV_TENANT_ID={DEV_TENANT_ID}")
    print(f"DEV_TENANT_SCHEMA={schema}")

    subprocess.run([sys.executable, str(ROOT / "scripts/bootstrap_database.py")], check=True, cwd=ROOT)
    subprocess.run(
        ["uv", "run", "python", "scripts/migrate_tenant.py", "--schema", schema],
        cwd=ROOT,
        check=True,
    )

    with psycopg.connect(url) as conn:
        conn.execute(f'CREATE SCHEMA IF NOT EXISTS "{schema}"')
        with conn.transaction():
            conn.execute(f'SET LOCAL search_path TO "{schema}", bidboard_shared, public')
            conn.execute("SELECT set_config('app.tenant_id', %s, true)", (str(DEV_TENANT_ID),))
            ensure_org_settings(
                conn,
                DEV_TENANT_ID,
                DEV_USER_ID,
                bidboard_enabled=True,
            )
        conn.execute(f'SELECT COUNT(*) FROM "{schema}".tag').fetchone()
        print("org_settings.feature_flags.bidboard=true")
        print("tag table OK")
    print("preview_dev_setup complete")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())