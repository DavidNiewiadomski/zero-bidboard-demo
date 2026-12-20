#!/usr/bin/env python3
"""Run alembic upgrade head for a tenant schema."""

from __future__ import annotations

import argparse
import os
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--schema", required=True)
    parser.add_argument("--revision", default="head")
    args = parser.parse_args()
    env = os.environ.copy()
    cmd = [
        "uv",
        "run",
        "alembic",
        "-x",
        f"tenant_schema={args.schema}",
        "upgrade",
        args.revision,
    ]
    return subprocess.call(cmd, cwd=ROOT, env=env)


if __name__ == "__main__":
    raise SystemExit(main())