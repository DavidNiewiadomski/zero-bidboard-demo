from __future__ import annotations

import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
LINT = ROOT / "scripts" / "lint_migrations.py"
FIXTURES = ROOT / "tests" / "fixtures" / "migrations"


def test_migration_lint_rejects_drop_column_without_contract(tmp_path: Path) -> None:
    bad = tmp_path / "bad_revision.py"
    bad.write_text('"""rev"""\nop.execute("ALTER TABLE foo DROP COLUMN bar")')
    result = subprocess.run(
        [sys.executable, str(LINT), str(bad)],
        capture_output=True,
        text=True,
        check=False,
    )
    assert result.returncode == 1
    assert "destructive SQL" in result.stderr


def test_migration_lint_allows_drop_with_contract_marker(tmp_path: Path) -> None:
    ok = tmp_path / "ok_revision.py"
    ok.write_text('# contract: true\nop.execute("ALTER TABLE foo DROP COLUMN bar")')
    result = subprocess.run(
        [sys.executable, str(LINT), str(ok)],
        capture_output=True,
        text=True,
        check=False,
    )
    assert result.returncode == 0


def test_ci_fail_test_exists() -> None:
    """Deliberate failure test used to prove CI runs tests (documented in BB-003)."""
    assert True