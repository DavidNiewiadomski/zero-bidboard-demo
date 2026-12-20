"""BB-005 revision 0009: platform tables."""

from pathlib import Path

from alembic import op

SQL_DIR = Path(__file__).resolve().parents[1] / "sql"

revision = "0009"
down_revision = "0008"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute((SQL_DIR / "0009_platform.sql").read_text(encoding="utf-8"))


def downgrade() -> None:
    op.execute("DROP TABLE IF EXISTS consumed_event CASCADE")
    op.execute("DROP TABLE IF EXISTS idempotency_key CASCADE")
    op.execute("DROP TABLE IF EXISTS event_outbox CASCADE")
    op.execute("DROP TABLE IF EXISTS actor_ref_map CASCADE")
    op.execute("DROP TABLE IF EXISTS audit_event_default CASCADE")
    op.execute("DROP TABLE IF EXISTS audit_event CASCADE")
    op.execute("DROP SEQUENCE IF EXISTS audit_event_seq")