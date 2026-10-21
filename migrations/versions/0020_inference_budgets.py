"""Explicitly initialized cumulative hosted budgets; historical accounting is unchanged."""

import sqlalchemy as sa
from alembic import op

revision = "0020_inference_budgets"
down_revision = "0019_voice_operations"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "inference_budgets",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("policy_hash", sa.String(64), nullable=False),
        sa.Column("frozen", sa.Boolean(), nullable=False),
        *[
            sa.Column(n, sa.BigInteger(), nullable=False)
            for n in ("requests", "tokens", "micro_usd")
        ],
        sa.CheckConstraint(
            "requests >= 0 AND tokens >= 0 AND micro_usd >= 0", name="ck_inference_balance"
        ),
    )
    op.create_table(
        "inference_reservations",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column(
            "budget_id", sa.String(36), sa.ForeignKey("inference_budgets.id"), nullable=False
        ),
        sa.Column("user_id", sa.String(36), sa.ForeignKey("users.id", ondelete="SET NULL")),
        sa.Column("attempt_key", sa.String(64), nullable=False),
        sa.Column("model_id", sa.String(255), nullable=False),
        sa.Column("policy", sa.JSON(), nullable=False),
        sa.Column("state", sa.String(16), nullable=False),
        sa.Column("tokens", sa.BigInteger(), nullable=False),
        sa.Column("micro_usd", sa.BigInteger(), nullable=False),
        sa.Column("reason", sa.String(64)),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.UniqueConstraint("budget_id", "attempt_key", name="uq_inference_attempt"),
        sa.CheckConstraint("tokens >= 0 AND micro_usd >= 0", name="ck_inference_reservation"),
        sa.CheckConstraint(
            "state IN ('reserved','dispatched','settled','cancelled','unknown')",
            name="ck_inference_state",
        ),
    )
    op.create_index(
        "ix_inference_owner_state", "inference_reservations", ["budget_id", "user_id", "state"]
    )


def downgrade() -> None:
    raise RuntimeError("Forward-only: retain unresolved provider liabilities")
