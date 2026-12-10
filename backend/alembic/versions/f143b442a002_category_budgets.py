"""Category budgets."""

import sqlalchemy as sa
from alembic import op

revision = "f143b442a002"
down_revision = "f143b442a001"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "category_budgets",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("user_id", sa.Uuid(), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
        sa.Column("category_id", sa.Uuid(), sa.ForeignKey("categories.id", ondelete="CASCADE"), nullable=False),
        sa.Column("amount", sa.Numeric(14, 2), nullable=False),
        sa.Column("period", sa.String(12), nullable=False),
        sa.UniqueConstraint("user_id", "category_id", "period", name="uq_category_budget_period"),
    )
    op.create_index("ix_category_budgets_user_id", "category_budgets", ["user_id"])


def downgrade() -> None:
    op.drop_table("category_budgets")
