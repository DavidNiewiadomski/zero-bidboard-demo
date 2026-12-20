from __future__ import annotations

from app.audit.canonical import GENESIS_PREV_HASH, compute_entry_hash


def test_genesis_and_stable_hash() -> None:
    row = {"tenant_id": "t1", "seq": 1, "action": "created"}
    h1 = compute_entry_hash(GENESIS_PREV_HASH, row)
    h2 = compute_entry_hash(GENESIS_PREV_HASH, row)
    assert h1 == h2
    assert len(h1) == 64