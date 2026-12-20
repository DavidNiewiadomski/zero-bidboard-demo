from __future__ import annotations

import json
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "openapi" / "bidding.openapi.json"


def test_openapi_generator_writes_schema() -> None:
    subprocess.run(
        ["uv", "run", "python", "scripts/generate_openapi.py"],
        cwd=ROOT,
        check=True,
    )
    schema = json.loads(OUT.read_text(encoding="utf-8"))
    assert schema["info"]["title"] == "bidding"
    paths = schema.get("paths", {})
    assert "/api/bidding/v1/tags" in paths or any("tags" in p for p in paths)