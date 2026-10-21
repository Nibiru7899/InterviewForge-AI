"""Immutable learning catalogs, plans and ordered actions; no assessment changes."""

import sqlalchemy as sa
from alembic import op

revision = "0017_learning_plans"
down_revision = "0016_agent_attempt_accounting"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "learning_catalogs",
        sa.Column("version", sa.String(64), primary_key=True),
        sa.Column("content_hash", sa.String(64), nullable=False),
        sa.Column("snapshot", sa.JSON(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_table(
        "learning_plans",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("user_id", sa.String(36), sa.ForeignKey("users.id"), nullable=False),
        sa.Column(
            "catalog_version",
            sa.String(64),
            sa.ForeignKey("learning_catalogs.version"),
            nullable=False,
        ),
        sa.Column("policy_version", sa.String(64), nullable=False),
        sa.Column("input_fingerprint", sa.String(64), nullable=False),
        sa.Column(
            "assessment_id", sa.String(36), sa.ForeignKey("assessment_sessions.id"), nullable=True
        ),
        sa.Column(
            "target_session_id",
            sa.String(36),
            sa.ForeignKey("assessment_sessions.id"),
            nullable=True,
        ),
        sa.Column("weekly_minutes", sa.Integer(), nullable=False),
        sa.Column("encrypted_snapshot", sa.Text(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.UniqueConstraint("user_id", "input_fingerprint"),
        sa.CheckConstraint("weekly_minutes BETWEEN 15 AND 2400", name="ck_learning_budget"),
    )
    op.create_index("ix_learning_plans_user_id", "learning_plans", ["user_id"])
    op.create_table(
        "learning_plan_actions",
        sa.Column("plan_id", sa.String(36), sa.ForeignKey("learning_plans.id"), primary_key=True),
        sa.Column("ordinal", sa.Integer(), primary_key=True),
        sa.Column("encrypted_payload", sa.Text(), nullable=False),
    )
    op.create_table(
        "learning_plan_requests",
        sa.Column("user_id", sa.String(36), sa.ForeignKey("users.id"), primary_key=True),
        sa.Column("key", sa.String(128), primary_key=True),
        sa.Column("request_hash", sa.String(64), nullable=False),
        sa.Column("plan_id", sa.String(36), sa.ForeignKey("learning_plans.id"), nullable=False),
    )
    op.create_index("ix_learning_plan_requests_plan_id", "learning_plan_requests", ["plan_id"])


def downgrade() -> None:
    raise RuntimeError("Forward-only: preserve historical learning plans")
