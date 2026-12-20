from __future__ import annotations

import json
from functools import lru_cache
from pathlib import Path
from typing import Any

import jsonschema

SCHEMA_DIR = Path(__file__).resolve().parent / "schemas"


@lru_cache(maxsize=32)
def load_schema(event_type: str) -> dict[str, Any]:
    path = SCHEMA_DIR / f"{event_type}.v1.json"
    if not path.is_file():
        msg = f"missing schema: {path.name}"
        raise FileNotFoundError(msg)
    return json.loads(path.read_text(encoding="utf-8"))


def validate_envelope(envelope: dict[str, Any]) -> None:
    event_type = envelope["event_type"]
    schema = load_schema(event_type)
    jsonschema.validate(instance=envelope, schema=schema)