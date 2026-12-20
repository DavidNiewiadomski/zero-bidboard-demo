#!/usr/bin/env python3
"""Generate OpenAPI JSON from the FastAPI app (BB-009, spec §12.15)."""

from __future__ import annotations

import json
from pathlib import Path

from app.main import create_app

OUT = Path(__file__).resolve().parents[1] / "openapi" / "bidding.openapi.json"


def main() -> int:
    app = create_app()
    schema = app.openapi()
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(schema, indent=2) + "\n", encoding="utf-8")
    print(f"Wrote {OUT}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())