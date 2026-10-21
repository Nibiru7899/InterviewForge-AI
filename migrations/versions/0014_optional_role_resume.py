"""Role assessment may omit a resume; existing context and reports are retained."""

import sqlalchemy as sa
from alembic import op

revision = "0014_optional_role_resume"
down_revision = "0013_session_project_snapshot"
branch_labels = None
depends_on = None


def upgrade() -> None:
    with op.batch_alter_table("assessment_sessions") as batch:
        batch.alter_column("resume_version_id", existing_type=sa.String(36), nullable=True)


def downgrade() -> None:
    raise RuntimeError("Forward-only: no-resume sessions cannot be assigned fabricated resumes")
