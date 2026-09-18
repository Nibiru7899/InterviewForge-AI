"""adaptive interview persistence

Revision ID: 0002_adaptive_interview
Revises: 0001_initial_foundation
Create Date: 2026-09-17
"""

import sqlalchemy as sa
from alembic import op

revision = "0002_adaptive_interview"
down_revision = "0001_initial_foundation"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "resume_spans",
        sa.Column("id", sa.String(64), primary_key=True),
        sa.Column(
            "resume_version_id", sa.String(36), sa.ForeignKey("resume_versions.id"), nullable=False
        ),
        sa.Column("start_offset", sa.Integer(), nullable=False),
        sa.Column("end_offset", sa.Integer(), nullable=False),
    )
    op.create_index("ix_resume_spans_resume_version_id", "resume_spans", ["resume_version_id"])
    op.add_column("assessment_sessions", sa.Column("started_at", sa.DateTime(timezone=True)))
    op.add_column("assessment_sessions", sa.Column("completed_at", sa.DateTime(timezone=True)))
    op.add_column(
        "assessment_sessions", sa.Column("question_budget", sa.Integer(), server_default="12")
    )
    op.add_column(
        "assessment_sessions", sa.Column("time_budget_seconds", sa.Integer(), server_default="2700")
    )
    op.add_column("assessment_sessions", sa.Column("stopping_reason", sa.String(64)))
    op.add_column(
        "session_competency_states",
        sa.Column("coverage_status", sa.String(32), server_default="not_assessed"),
    )
    op.add_column(
        "session_competency_states", sa.Column("highest_difficulty", sa.Float(), server_default="0")
    )
    op.create_table(
        "candidate_profiles",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column(
            "session_id",
            sa.String(36),
            sa.ForeignKey("assessment_sessions.id"),
            nullable=False,
            unique=True,
        ),
        sa.Column("encrypted_payload", sa.Text(), nullable=False),
        sa.Column("source", sa.String(32), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_table(
        "interview_blueprints",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column(
            "session_id",
            sa.String(36),
            sa.ForeignKey("assessment_sessions.id"),
            nullable=False,
            unique=True,
        ),
        sa.Column("encrypted_payload", sa.Text(), nullable=False),
        sa.Column("source", sa.String(32), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_table(
        "interview_turns",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column(
            "session_id", sa.String(36), sa.ForeignKey("assessment_sessions.id"), nullable=False
        ),
        sa.Column("sequence", sa.Integer(), nullable=False),
        sa.Column("question_id", sa.String(160), nullable=False),
        sa.Column("question_version", sa.String(32), nullable=False),
        sa.Column("primary_competency_id", sa.String(128), nullable=False),
        sa.Column("encrypted_question", sa.Text(), nullable=False),
        sa.Column("encrypted_answer", sa.Text()),
        sa.Column("idempotency_key", sa.String(128)),
        sa.Column("status", sa.String(32), nullable=False),
        sa.Column("asked_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("answered_at", sa.DateTime(timezone=True)),
        sa.UniqueConstraint("session_id", "sequence"),
    )
    op.create_index("ix_interview_turns_session_id", "interview_turns", ["session_id"])
    op.create_table(
        "question_selection_decisions",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column(
            "session_id", sa.String(36), sa.ForeignKey("assessment_sessions.id"), nullable=False
        ),
        sa.Column("turn_sequence", sa.Integer(), nullable=False),
        sa.Column("selected_question_id", sa.String(160)),
        sa.Column("utility_score", sa.Float()),
        sa.Column("breakdown", sa.JSON(), nullable=False),
        sa.Column("stopping_reason", sa.String(64)),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index(
        "ix_question_selection_decisions_session_id", "question_selection_decisions", ["session_id"]
    )
    op.create_table(
        "competency_evidence",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column(
            "session_id", sa.String(36), sa.ForeignKey("assessment_sessions.id"), nullable=False
        ),
        sa.Column("turn_id", sa.String(36), sa.ForeignKey("interview_turns.id"), nullable=False),
        sa.Column("competency_id", sa.String(128), nullable=False),
        sa.Column("novelty_family", sa.String(128), nullable=False),
        sa.Column("score", sa.Float(), nullable=False),
        sa.Column("reliability", sa.Float(), nullable=False),
        sa.Column("start_offset", sa.Integer(), nullable=False),
        sa.Column("end_offset", sa.Integer(), nullable=False),
        sa.Column("encrypted_quote", sa.Text(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_competency_evidence_session_id", "competency_evidence", ["session_id"])
    op.create_index("ix_competency_evidence_turn_id", "competency_evidence", ["turn_id"])
    op.create_table(
        "agent_calls",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column(
            "session_id", sa.String(36), sa.ForeignKey("assessment_sessions.id"), nullable=False
        ),
        sa.Column("agent_role", sa.String(32), nullable=False),
        sa.Column("model_id", sa.String(255), nullable=False),
        sa.Column("outcome", sa.String(32), nullable=False),
        sa.Column("failure_code", sa.String(64)),
        sa.Column("latency_ms", sa.Integer()),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_agent_calls_session_id", "agent_calls", ["session_id"])


def downgrade() -> None:
    for table in (
        "agent_calls",
        "competency_evidence",
        "question_selection_decisions",
        "interview_turns",
        "interview_blueprints",
        "candidate_profiles",
        "resume_spans",
    ):
        op.drop_table(table)
    op.drop_column("session_competency_states", "highest_difficulty")
    op.drop_column("session_competency_states", "coverage_status")
    for column in (
        "stopping_reason",
        "time_budget_seconds",
        "question_budget",
        "completed_at",
        "started_at",
    ):
        op.drop_column("assessment_sessions", column)
