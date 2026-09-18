"""skill gap focused practice

Revision ID: 0005_skill_gap_practice
Revises: 0004_dynamic_project_interviews
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0005_skill_gap_practice"
down_revision: str | None = "0004_dynamic_project_interviews"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column("assessment_sessions", sa.Column("parent_session_id", sa.String(36)))
    op.add_column(
        "assessment_sessions",
        sa.Column("target_competency_ids", sa.JSON(), server_default="[]", nullable=False),
    )


def downgrade() -> None:
    op.drop_column("assessment_sessions", "target_competency_ids")
    op.drop_column("assessment_sessions", "parent_session_id")
