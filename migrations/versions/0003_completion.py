"""completion reports, recovery, privacy, and progress

Revision ID: 0003_completion
Revises: 0002_adaptive_interview
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0003_completion"
down_revision: str | None = "0002_adaptive_interview"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column("assessment_sessions", sa.Column("active_started_at", sa.DateTime(timezone=True)))
    op.add_column(
        "assessment_sessions", sa.Column("active_seconds", sa.Integer(), server_default="0")
    )
    op.add_column(
        "question_selection_decisions",
        sa.Column("exclusions", sa.JSON(), server_default="{}"),
    )
    op.add_column(
        "competency_evidence",
        sa.Column("criterion_id", sa.String(128), server_default="aggregate"),
    )
    op.create_index(
        "uq_interview_turn_session_idempotency",
        "interview_turns",
        ["session_id", "idempotency_key"],
        unique=True,
    )
    op.create_table(
        "clarification_events",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column(
            "session_id", sa.String(36), sa.ForeignKey("assessment_sessions.id"), nullable=False
        ),
        sa.Column(
            "turn_id",
            sa.String(36),
            sa.ForeignKey("interview_turns.id"),
            nullable=False,
            unique=True,
        ),
        sa.Column("encrypted_request", sa.Text(), nullable=False),
        sa.Column("encrypted_response", sa.Text(), nullable=False),
        sa.Column("source", sa.String(32), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_clarification_events_session_id", "clarification_events", ["session_id"])
    op.create_table(
        "assessment_reports",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column(
            "session_id",
            sa.String(36),
            sa.ForeignKey("assessment_sessions.id"),
            nullable=False,
            unique=True,
        ),
        sa.Column("facts", sa.JSON(), nullable=False),
        sa.Column("encrypted_narrative", sa.Text(), nullable=False),
        sa.Column("narrative_source", sa.String(32), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_table(
        "skill_memories",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("user_id", sa.String(36), sa.ForeignKey("users.id"), nullable=False),
        sa.Column("role_id", sa.String(128), nullable=False),
        sa.Column("competency_id", sa.String(128), nullable=False),
        sa.Column("status", sa.String(32), nullable=False),
        sa.Column("mastery_summary", sa.Float(), nullable=False),
        sa.Column("evidence_sessions", sa.Integer(), server_default="1", nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.UniqueConstraint("user_id", "role_id", "competency_id"),
    )
    op.create_index("ix_skill_memories_user_id", "skill_memories", ["user_id"])


def downgrade() -> None:
    op.drop_table("skill_memories")
    op.drop_table("assessment_reports")
    op.drop_table("clarification_events")
    op.drop_index("uq_interview_turn_session_idempotency", table_name="interview_turns")
    op.drop_column("competency_evidence", "criterion_id")
    op.drop_column("question_selection_decisions", "exclusions")
    op.drop_column("assessment_sessions", "active_seconds")
    op.drop_column("assessment_sessions", "active_started_at")
