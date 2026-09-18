"""dynamic and project-grounded interviews

Revision ID: 0004_dynamic_project_interviews
Revises: 0003_completion
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0004_dynamic_project_interviews"
down_revision: str | None = "0003_completion"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "resume_projects",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column(
            "resume_version_id", sa.String(36), sa.ForeignKey("resume_versions.id"), nullable=False
        ),
        sa.Column("encrypted_payload", sa.Text(), nullable=False),
        sa.Column("source_span_ids", sa.JSON(), nullable=False),
        sa.Column("is_confirmed", sa.Boolean(), server_default=sa.false(), nullable=False),
        sa.Column("confirmed_at", sa.DateTime(timezone=True)),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index(
        "ix_resume_projects_resume_version_id", "resume_projects", ["resume_version_id"]
    )
    op.add_column(
        "assessment_sessions", sa.Column("mode", sa.String(32), server_default="adaptive_role")
    )
    op.add_column(
        "assessment_sessions",
        sa.Column("selected_project_id", sa.String(36)),
    )
    if op.get_bind().dialect.name != "sqlite":
        op.create_foreign_key(
            "fk_assessment_sessions_selected_project_id",
            "assessment_sessions",
            "resume_projects",
            ["selected_project_id"],
            ["id"],
        )
    op.add_column(
        "interview_turns", sa.Column("question_source", sa.String(32), server_default="catalog")
    )
    op.add_column(
        "interview_turns",
        sa.Column("question_intent", sa.String(32), server_default="switch_competency"),
    )
    op.add_column("interview_turns", sa.Column("difficulty", sa.Float(), server_default="0.5"))
    op.add_column("interview_turns", sa.Column("parent_turn_id", sa.String(36)))
    op.add_column("interview_turns", sa.Column("prompt_hash", sa.String(64)))
    op.add_column(
        "interview_turns", sa.Column("generation_validation", sa.JSON(), server_default="{}")
    )
    op.add_column("interview_turns", sa.Column("fallback_reason", sa.String(64)))
    op.add_column("interview_turns", sa.Column("follow_up_signals", sa.JSON(), server_default="{}"))
    op.create_table(
        "planner_actions",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column(
            "session_id", sa.String(36), sa.ForeignKey("assessment_sessions.id"), nullable=False
        ),
        sa.Column(
            "after_turn_id",
            sa.String(36),
            sa.ForeignKey("interview_turns.id"),
            nullable=False,
            unique=True,
        ),
        sa.Column("proposed_action", sa.String(32), nullable=False),
        sa.Column("approved_action", sa.String(32), nullable=False),
        sa.Column("target_competency_id", sa.String(128), nullable=False),
        sa.Column("target_difficulty", sa.Float(), nullable=False),
        sa.Column("reason_codes", sa.JSON(), nullable=False),
        sa.Column("source", sa.String(32), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_planner_actions_session_id", "planner_actions", ["session_id"])


def downgrade() -> None:
    op.drop_table("planner_actions")
    for column in (
        "follow_up_signals",
        "fallback_reason",
        "generation_validation",
        "prompt_hash",
        "parent_turn_id",
        "difficulty",
        "question_intent",
        "question_source",
    ):
        op.drop_column("interview_turns", column)
    if op.get_bind().dialect.name != "sqlite":
        op.drop_constraint(
            "fk_assessment_sessions_selected_project_id",
            "assessment_sessions",
            type_="foreignkey",
        )
    op.drop_column("assessment_sessions", "selected_project_id")
    op.drop_column("assessment_sessions", "mode")
    op.drop_table("resume_projects")
