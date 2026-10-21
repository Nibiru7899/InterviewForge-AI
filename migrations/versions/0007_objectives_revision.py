"""Assessment objectives, grounded familiarity, and private revision attempts."""

import sqlalchemy as sa
from alembic import op

revision = "0007_objectives_revision"
down_revision = "0006_role_free_projects"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column(
        "session_competency_states",
        sa.Column("familiarity", sa.JSON(), nullable=False, server_default="{}"),
    )
    for column in (
        sa.Column("reference_question_id", sa.String(160), nullable=True),
        sa.Column("assessment_objective", sa.JSON(), nullable=False, server_default="{}"),
        sa.Column("rubric_snapshot", sa.JSON(), nullable=False, server_default="{}"),
        sa.Column("question_signature", sa.String(64), nullable=True),
    ):
        op.add_column("interview_turns", column)
    op.create_table(
        "revision_bookmarks",
        sa.Column("turn_id", sa.String(36), sa.ForeignKey("interview_turns.id"), primary_key=True),
        sa.Column("user_id", sa.String(36), sa.ForeignKey("users.id"), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_revision_bookmarks_user_id", "revision_bookmarks", ["user_id"])
    op.create_table(
        "revision_attempts",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("turn_id", sa.String(36), sa.ForeignKey("interview_turns.id"), nullable=False),
        sa.Column("user_id", sa.String(36), sa.ForeignKey("users.id"), nullable=False),
        sa.Column("encrypted_answer", sa.Text(), nullable=False),
        sa.Column("idempotency_key", sa.String(128), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.UniqueConstraint("turn_id", "idempotency_key", name="uq_revision_attempt_submission"),
    )
    op.create_index("ix_revision_attempts_turn_id", "revision_attempts", ["turn_id"])
    op.create_index("ix_revision_attempts_user_id", "revision_attempts", ["user_id"])


def downgrade() -> None:
    op.drop_table("revision_attempts")
    op.drop_table("revision_bookmarks")
    for name in (
        "question_signature",
        "rubric_snapshot",
        "assessment_objective",
        "reference_question_id",
    ):
        op.drop_column("interview_turns", name)
    op.drop_column("session_competency_states", "familiarity")
