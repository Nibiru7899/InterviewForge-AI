"""Source-backed candidate context is separate from assessed competency evidence."""

import sqlalchemy as sa
from alembic import op

revision = "0015_candidate_topic_anchors"
down_revision = "0014_optional_role_resume"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "candidate_topic_anchors",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column(
            "session_id", sa.String(36), sa.ForeignKey("assessment_sessions.id"), nullable=False
        ),
        sa.Column("turn_id", sa.String(36), sa.ForeignKey("interview_turns.id"), nullable=False),
        sa.Column("answer_version", sa.String(64), nullable=False),
        sa.Column("topic_id", sa.String(160), nullable=False),
        sa.Column("competency_id", sa.String(128), nullable=False),
        sa.Column("start_offset", sa.Integer(), nullable=False),
        sa.Column("end_offset", sa.Integer(), nullable=False),
        sa.Column("encrypted_quote", sa.Text(), nullable=False),
        sa.Column("stance", sa.String(24), nullable=False),
        sa.Column("evidence_kind", sa.String(32), nullable=False),
        sa.Column("relevance", sa.String(16), nullable=False),
        sa.Column("probe_eligible", sa.Boolean(), nullable=False),
        sa.Column("version", sa.String(32), nullable=False),
        sa.UniqueConstraint("turn_id", "topic_id", name="uq_anchor_turn_topic"),
    )
    op.create_index(
        "ix_candidate_topic_anchors_session_id", "candidate_topic_anchors", ["session_id"]
    )
    op.create_index("ix_candidate_topic_anchors_turn_id", "candidate_topic_anchors", ["turn_id"])


def downgrade() -> None:
    raise RuntimeError("Forward-only: preserve candidate provenance and historical context")
