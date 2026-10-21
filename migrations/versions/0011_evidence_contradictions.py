"""Keep explicit evidence conflicts and their resolution history."""

import sqlalchemy as sa
from alembic import op

revision = "0011_evidence_contradictions"
down_revision = "0010_resume_measurement"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("agent_calls", sa.Column("operation_id", sa.String(36), nullable=True))
    op.create_index("ix_agent_calls_operation_id", "agent_calls", ["operation_id"])
    op.create_table(
        "evidence_contradictions",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("session_id", sa.String(36), sa.ForeignKey("assessment_sessions.id")),
        sa.Column("competency_id", sa.String(128), nullable=False),
        sa.Column(
            "evidence_a_id", sa.String(36), sa.ForeignKey("competency_evidence.id"), nullable=False
        ),
        sa.Column(
            "evidence_b_id",
            sa.String(36),
            sa.ForeignKey("competency_evidence.id"),
            nullable=False,
            unique=True,
        ),
        sa.Column("encrypted_conflict_summary", sa.Text(), nullable=False),
        sa.Column("status", sa.String(16), nullable=False),
        sa.Column("resolution_evidence_id", sa.String(36), sa.ForeignKey("competency_evidence.id")),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("resolved_at", sa.DateTime(timezone=True)),
    )
    op.create_index(
        "ix_evidence_contradictions_session_id", "evidence_contradictions", ["session_id"]
    )


def downgrade() -> None:
    op.drop_table("evidence_contradictions")
    op.drop_index("ix_agent_calls_operation_id", table_name="agent_calls")
    op.drop_column("agent_calls", "operation_id")
