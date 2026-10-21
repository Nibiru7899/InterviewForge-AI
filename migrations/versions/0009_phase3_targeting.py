"""Optional reviewed job targeting. No transcripts or audio are duplicated."""

import sqlalchemy as sa
from alembic import op

revision = "0009_phase3_targeting"
down_revision = "0008_agent_operations"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("agent_calls", sa.Column("returned_model_id", sa.String(255), nullable=True))
    op.add_column(
        "assessment_sessions", sa.Column("encrypted_job_description", sa.Text(), nullable=True)
    )
    op.add_column(
        "assessment_sessions",
        sa.Column("job_targeting", sa.JSON(), nullable=False, server_default="{}"),
    )


def downgrade() -> None:
    op.drop_column("agent_calls", "returned_model_id")
    op.drop_column("assessment_sessions", "job_targeting")
    op.drop_column("assessment_sessions", "encrypted_job_description")
