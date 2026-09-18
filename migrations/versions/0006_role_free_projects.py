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


def upgrade() -> None:
    with op.batch_alter_table("resume_projects") as batch:
        batch.add_column(
            sa.Column("extraction_source", sa.String(32), server_default="deterministic")
        )
        batch.add_column(sa.Column("extraction_validation", sa.JSON(), server_default="{}"))
    with op.batch_alter_table("assessment_sessions") as batch:
        batch.alter_column("role_id", existing_type=sa.String(128), nullable=True)
        batch.alter_column("role_version", existing_type=sa.String(32), nullable=True)
    with op.batch_alter_table("agent_calls") as batch:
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
