"""Cached grounded profiles, durable interview operations, and call instrumentation."""

import sqlalchemy as sa
from alembic import op

revision = "0008_agent_operations"
down_revision = "0007_objectives_revision"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "resume_profile_cache",
        sa.Column(
            "resume_version_id",
            sa.String(36),
            sa.ForeignKey("resume_versions.id"),
            primary_key=True,
        ),
        sa.Column("encrypted_payload", sa.Text(), nullable=False),
        sa.Column("source", sa.String(32), nullable=False),
        sa.Column("model_id", sa.String(255), nullable=False),
        sa.Column("contract_version", sa.String(32), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_table(
        "interview_operations",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column(
            "session_id", sa.String(36), sa.ForeignKey("assessment_sessions.id"), nullable=False
        ),
        sa.Column("turn_id", sa.String(36), sa.ForeignKey("interview_turns.id"), nullable=True),
        sa.Column("kind", sa.String(16), nullable=False),
        sa.Column("idempotency_key", sa.String(128), nullable=False),
        sa.Column("request_hash", sa.String(64), nullable=False),
        sa.Column("status", sa.String(16), nullable=False),
        sa.Column("active_slot", sa.Integer(), nullable=True),
        sa.Column("failure_code", sa.String(32), nullable=True),
        sa.Column("latency_ms", sa.Integer(), nullable=True),
        sa.Column("execution_ms", sa.Integer(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("completed_at", sa.DateTime(timezone=True), nullable=True),
        sa.UniqueConstraint("session_id", "idempotency_key", name="uq_operation_submission"),
        sa.UniqueConstraint("session_id", "active_slot", name="uq_session_active_operation"),
    )
    op.create_index("ix_interview_operations_session_id", "interview_operations", ["session_id"])
    op.add_column(
        "agent_calls", sa.Column("request_count", sa.Integer(), nullable=False, server_default="0")
    )
    op.add_column("agent_calls", sa.Column("prompt_tokens", sa.Integer(), nullable=True))
    op.add_column("agent_calls", sa.Column("completion_tokens", sa.Integer(), nullable=True))


def downgrade() -> None:
    for name in ("completion_tokens", "prompt_tokens", "request_count"):
        op.drop_column("agent_calls", name)
    op.drop_table("interview_operations")
    op.drop_table("resume_profile_cache")
