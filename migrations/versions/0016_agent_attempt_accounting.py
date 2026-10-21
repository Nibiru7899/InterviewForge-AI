"""Add nullable prompt metadata and child attempts to the authoritative AgentCall ledger."""

import sqlalchemy as sa
from alembic import op

revision = "0016_agent_attempt_accounting"
down_revision = "0015_candidate_topic_anchors"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("agent_calls", sa.Column("prompt_version", sa.String(64), nullable=True))
    op.add_column("agent_calls", sa.Column("prompt_characters", sa.Integer(), nullable=True))
    op.add_column("agent_calls", sa.Column("request_bytes", sa.Integer(), nullable=True))
    op.create_table(
        "agent_attempts",
        sa.Column(
            "agent_call_id",
            sa.String(36),
            sa.ForeignKey("agent_calls.id", ondelete="CASCADE"),
            primary_key=True,
        ),
        sa.Column("ordinal", sa.Integer(), primary_key=True),
        sa.Column("request_bytes", sa.Integer(), nullable=False),
        sa.Column("prompt_characters", sa.Integer(), nullable=False),
        sa.Column("outcome", sa.String(32), nullable=False),
        sa.Column("latency_ms", sa.Integer(), nullable=True),
        sa.Column("http_status", sa.Integer(), nullable=True),
        sa.Column("prompt_tokens", sa.Integer(), nullable=True),
        sa.Column("completion_tokens", sa.Integer(), nullable=True),
        sa.Column("returned_model_id", sa.String(255), nullable=True),
        sa.Column("schema_valid", sa.Boolean(), nullable=True),
    )
    # The composite PK starts with agent_call_id and indexes cascade lookups.


def downgrade() -> None:
    raise RuntimeError("Forward-only: preserve historical inference accounting")
