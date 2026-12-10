"""Push subscriptions and per-day reminder delivery state."""

import sqlalchemy as sa
from alembic import op

revision = "f143b442a001"
down_revision = "221fd30f9ac7"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("reminder_settings", sa.Column("last_sent_on", sa.Date()))
    op.create_table(
        "push_subscriptions",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("user_id", sa.Uuid(), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
        sa.Column("endpoint", sa.String(1024), nullable=False),
        sa.Column("keys_p256dh", sa.String(96), nullable=False),
        sa.Column("keys_auth", sa.String(48), nullable=False),
        sa.UniqueConstraint("user_id", "endpoint", name="uq_push_subscription_user_endpoint"),
    )
    op.create_index("ix_push_subscriptions_user_id", "push_subscriptions", ["user_id"])


def downgrade() -> None:
    op.drop_table("push_subscriptions")
    op.drop_column("reminder_settings", "last_sent_on")
