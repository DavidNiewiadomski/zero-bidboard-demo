#!/usr/bin/env python3
"""Mint a local HS256 JWT for preview / manual API testing."""

from __future__ import annotations

import argparse
import json
import os
import sys
from datetime import UTC, datetime, timedelta
from uuid import UUID, uuid4

import jwt

DEFAULT_TENANT = "00000000-0000-4000-8000-000000000001"
DEFAULT_USER = "00000000-0000-4000-8000-000000000002"


def main() -> int:
    parser = argparse.ArgumentParser(description="Mint a dev JWT for the bidding API.")
    parser.add_argument("--tenant-id", default=os.getenv("DEV_TENANT_ID", DEFAULT_TENANT), type=UUID)
    parser.add_argument("--user-id", default=os.getenv("DEV_USER_ID", DEFAULT_USER), type=UUID)
    parser.add_argument("--role", default="admin", choices=["admin", "member"])
    parser.add_argument("--hours", type=int, default=24)
    parser.add_argument("--secret", default=os.getenv("JWT_SECRET", "local-dev-only-change-me"))
    parser.add_argument("--audience", default=os.getenv("JWT_AUDIENCE", "bidding-local"))
    parser.add_argument("--json", action="store_true", help="Print claims + token as JSON")
    args = parser.parse_args()

    now = datetime.now(tz=UTC)
    claims = {
        "sub": str(args.user_id),
        "tenant_id": str(args.tenant_id),
        "role": args.role,
        "aud": args.audience,
        "iat": now,
        "exp": now + timedelta(hours=args.hours),
    }
    token = jwt.encode(claims, args.secret, algorithm="HS256")
    if args.json:
        print(json.dumps({"claims": {**claims, "iat": int(claims["iat"].timestamp()), "exp": int(claims["exp"].timestamp())}, "token": token}))
    else:
        print(token)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())