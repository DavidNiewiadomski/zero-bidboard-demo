"""BB-005 revision 0004: pursuit core."""

from pathlib import Path

from alembic import op

SQL_DIR = Path(__file__).resolve().parents[1] / "sql"

revision = "0004"
down_revision = "0003"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute((SQL_DIR / "0004_pursuit_core.sql").read_text(encoding="utf-8"))


def downgrade() -> None:
    tables = (
        "invitation",
        "package",
        "opportunity",
        "solicitation",
        "opportunity_group",
        "procurement",
    )
    for table in tables:
        op.execute(f"DROP TABLE IF EXISTS {table} CASCADE")