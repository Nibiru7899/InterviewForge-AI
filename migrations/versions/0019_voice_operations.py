"""Independent local voice consent and short-lived encrypted operation results."""

import sqlalchemy as sa
from alembic import op

revision = "0019_voice_operations"
down_revision = "0018_learning_execution"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "voice_consents",
        sa.Column("user_id", sa.String(36), sa.ForeignKey("users.id"), primary_key=True),
        sa.Column("enabled", sa.Boolean(), nullable=False),
        sa.Column("revision", sa.Integer(), nullable=False),
    )
    op.create_table(
        "transcription_results",
        sa.Column(
            "operation_id",
            sa.String(36),
            sa.ForeignKey("interview_operations.id"),
            primary_key=True,
        ),
        sa.Column("consent_revision", sa.Integer(), nullable=False),
        sa.Column("phase", sa.String(16), nullable=False),
        sa.Column("encrypted_payload", sa.Text(), nullable=True),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("deadline_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("clock_restored", sa.Boolean(), nullable=False),
        sa.Column("excluded_seconds", sa.Integer(), nullable=False),
    )
    op.create_index("ix_transcription_results_expires_at", "transcription_results", ["expires_at"])


def downgrade() -> None:
    raise RuntimeError("Forward-only: preserve consent and operation history")
