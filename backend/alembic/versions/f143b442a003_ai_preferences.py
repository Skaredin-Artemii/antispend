"""AI categorization preferences and daily quota."""

import sqlalchemy as sa
from alembic import op

revision = "f143b442a003"
down_revision = "f143b442a002"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("users", sa.Column("ai_enabled", sa.Boolean(), server_default=sa.true(), nullable=False))
    op.add_column("users", sa.Column("ai_requests_today", sa.Integer(), server_default="0", nullable=False))
    op.add_column("users", sa.Column("last_ai_reset_date", sa.Date()))


def downgrade() -> None:
    op.drop_column("users", "last_ai_reset_date")
    op.drop_column("users", "ai_requests_today")
    op.drop_column("users", "ai_enabled")
