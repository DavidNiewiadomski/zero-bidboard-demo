"""BB-005 revision 0008: work and time."""

from pathlib import Path

from alembic import op

SQL_DIR = Path(__file__).resolve().parents[1] / "sql"

revision = "0008"
down_revision = "0004"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute((SQL_DIR / "0008_work_time_part1.sql").read_text(encoding="utf-8"))
    op.execute((SQL_DIR / "0008_work_time_part2.sql").read_text(encoding="utf-8"))


def downgrade() -> None:
    for table in (
        "saved_view",
        "notification",
        "activity",
        "task",
        "stage_transition",
        "deadline",
    ):
        op.execute(f"DROP TABLE IF EXISTS {table} CASCADE")