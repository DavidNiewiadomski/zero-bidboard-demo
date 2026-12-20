"""BB-001: Verify spec §17.2 scaffold paths exist."""

from __future__ import annotations

import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[4]
MANIFEST = REPO_ROOT / "docs" / "bidboard" / "repo-layout-manifest.txt"

# Critical paths from spec §17.2 and BB-001 docs.
REQUIRED_DIRS = [
    "services/bidding/app/security",
    "services/bidding/migrations/versions",
    "services/bidding/tests/contract",
    "apps/bidboard-ui/src",
    "infra/bidding/cdk",
    "infra/bidding/copilot/bidding",
    "packages/zero_blocks_shim/zero_blocks",
]

REQUIRED_FILES = [
    "docs/bidboard/REPO-MAPPING.md",
    "docs/bidboard/00-repo-inspection.md",
    ".cursor/rules/bidboard.mdc",
]


class TestRepoLayout(unittest.TestCase):
    def test_manifest_file_exists_and_non_empty(self) -> None:
        self.assertTrue(MANIFEST.is_file(), f"missing manifest: {MANIFEST}")
        lines = [ln.strip() for ln in MANIFEST.read_text().splitlines() if ln.strip()]
        self.assertGreater(len(lines), 20, "manifest too short")

    def test_manifest_directories_exist(self) -> None:
        missing: list[str] = []
        for rel in MANIFEST.read_text().splitlines():
            rel = rel.strip()
            if not rel:
                continue
            if not (REPO_ROOT / rel).is_dir():
                missing.append(rel)
        self.assertEqual(missing, [], f"missing directories: {missing}")

    def test_required_anchor_paths(self) -> None:
        for rel in REQUIRED_DIRS:
            self.assertTrue((REPO_ROOT / rel).is_dir(), f"missing directory: {rel}")
        for rel in REQUIRED_FILES:
            self.assertTrue((REPO_ROOT / rel).is_file(), f"missing file: {rel}")


if __name__ == "__main__":
    unittest.main()
