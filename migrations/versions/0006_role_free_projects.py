"""role-free project interviews

Revision ID: 0006_role_free_projects
Revises: 0005_skill_gap_practice
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0006_role_free_projects"
down_revision: str | None = "0005_skill_gap_practice"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def _offline_phase5_tables() -> dict[str, sa.Table]:
    """Frozen input schema for SQLite --sql; never use today's ORM metadata."""
    metadata = sa.MetaData()
    sa.Table("users", metadata, sa.Column("id", sa.String(36), primary_key=True))
    sa.Table("resume_versions", metadata, sa.Column("id", sa.String(36), primary_key=True))
    sessions = sa.Table(
        "assessment_sessions",
        metadata,
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("user_id", sa.String(36), sa.ForeignKey("users.id"), nullable=False),
        sa.Column(
            "resume_version_id", sa.String(36), sa.ForeignKey("resume_versions.id"), nullable=False
        ),
        sa.Column("role_id", sa.String(128), nullable=False),
        sa.Column("role_version", sa.String(32), nullable=False),
        sa.Column("policy", sa.String(32), nullable=False),
        sa.Column("status", sa.String(32), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("started_at", sa.DateTime(timezone=True)),
        sa.Column("completed_at", sa.DateTime(timezone=True)),
        sa.Column("question_budget", sa.Integer(), server_default="12"),
        sa.Column("time_budget_seconds", sa.Integer(), server_default="2700"),
        sa.Column("stopping_reason", sa.String(64)),
        sa.Column("active_started_at", sa.DateTime(timezone=True)),
        sa.Column("active_seconds", sa.Integer(), server_default="0"),
        sa.Column("mode", sa.String(32), server_default="adaptive_role"),
        sa.Column("selected_project_id", sa.String(36)),
        sa.Column("parent_session_id", sa.String(36)),
        sa.Column("target_competency_ids", sa.JSON(), server_default="[]", nullable=False),
    )
    sa.Index("ix_assessment_sessions_user_id", sessions.c.user_id)
    sa.Index("ix_assessment_sessions_role_id", sessions.c.role_id)
    calls = sa.Table(
        "agent_calls",
        metadata,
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
    sa.Index("ix_agent_calls_session_id", calls.c.session_id)
    return {"assessment_sessions": sessions, "agent_calls": calls}


def upgrade() -> None:
    offline = (
        _offline_phase5_tables()
        if op.get_context().as_sql and op.get_bind().dialect.name == "sqlite"
        else {}
    )
    with op.batch_alter_table("resume_projects") as batch:
        batch.add_column(
            sa.Column("extraction_source", sa.String(32), server_default="deterministic")
        )
        batch.add_column(sa.Column("extraction_validation", sa.JSON(), server_default="{}"))
    with op.batch_alter_table(
        "assessment_sessions", copy_from=offline.get("assessment_sessions")
    ) as batch:
        batch.alter_column("role_id", existing_type=sa.String(128), nullable=True)
        batch.alter_column("role_version", existing_type=sa.String(32), nullable=True)
    with op.batch_alter_table("agent_calls", copy_from=offline.get("agent_calls")) as batch:
        batch.alter_column("session_id", existing_type=sa.String(36), nullable=True)
        batch.add_column(sa.Column("resume_version_id", sa.String(36), nullable=True))
        batch.create_foreign_key(
            "fk_agent_calls_resume_version_id", "resume_versions", ["resume_version_id"], ["id"]
        )
        batch.create_index("ix_agent_calls_resume_version_id", ["resume_version_id"])


def downgrade() -> None:
    with op.batch_alter_table("agent_calls") as batch:
        batch.drop_index("ix_agent_calls_resume_version_id")
        batch.drop_constraint("fk_agent_calls_resume_version_id", type_="foreignkey")
        batch.drop_column("resume_version_id")
        batch.alter_column("session_id", existing_type=sa.String(36), nullable=False)
    with op.batch_alter_table("assessment_sessions") as batch:
        batch.alter_column("role_version", existing_type=sa.String(32), nullable=False)
        batch.alter_column("role_id", existing_type=sa.String(128), nullable=False)
    with op.batch_alter_table("resume_projects") as batch:
        batch.drop_column("extraction_validation")
        batch.drop_column("extraction_source")
