"""BB-005 revision 0002: config tables."""

from pathlib import Path

from alembic import op

SQL_DIR = Path(__file__).resolve().parents[1] / "sql"

revision = "0002"
down_revision = "0001"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute((SQL_DIR / "0002_tenant_config.sql").read_text(encoding="utf-8"))


def downgrade() -> None:
    for table in (
        "scorecard_criterion",
        "scorecard_profile",
        "template",
        "custom_field",
        "tag",
        "reason_code",
        "stage_config",
        "persona_lens",
        "org_settings",
        "membership",
        "rule_profile",
    ):
        op.execute(f"DROP TABLE IF EXISTS {table} CASCADE")