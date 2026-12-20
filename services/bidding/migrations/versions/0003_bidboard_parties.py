"""BB-005 revision 0003: parties."""

from pathlib import Path

from alembic import op

SQL_DIR = Path(__file__).resolve().parents[1] / "sql"

revision = "0003"
down_revision = "0002"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute((SQL_DIR / "0003_parties.sql").read_text(encoding="utf-8"))


def downgrade() -> None:
    op.execute("DROP TABLE IF EXISTS bidder_profile CASCADE")
    op.execute("DROP TABLE IF EXISTS contact CASCADE")
    op.execute("DROP TABLE IF EXISTS firm CASCADE")