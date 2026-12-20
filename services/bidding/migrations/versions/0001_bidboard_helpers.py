"""BB-005 revision 0001: tenant helper functions."""

from pathlib import Path

from alembic import op

SQL_DIR = Path(__file__).resolve().parents[1] / "sql"


def _run(name: str) -> None:
    op.execute((SQL_DIR / name).read_text(encoding="utf-8"))


revision = "0001"
down_revision = None
branch_labels = None
depends_on = None


def upgrade() -> None:
    _run("0001_tenant_helpers.sql")


def downgrade() -> None:
    op.execute("DROP FUNCTION IF EXISTS touch_row() CASCADE")
    op.execute("DROP FUNCTION IF EXISTS forbid_mutation() CASCADE")