"""Separate offline-approved slot release from unknown financial liability."""

import sqlalchemy as sa
from alembic import op

revision = "0021_inference_slot_releases"
down_revision = "0020_inference_budgets"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "inference_receipts",
        sa.Column(
            "reservation_id",
            sa.String(36),
            sa.ForeignKey("inference_reservations.id"),
            primary_key=True,
        ),
        sa.Column("dispatched_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("finished_at", sa.DateTime(timezone=True)),
        sa.Column("generation_id", sa.String(255)),
        sa.Column("request_id", sa.String(255)),
        sa.Column("http_status", sa.Integer()),
        sa.Column("inputs", sa.BigInteger()),
        sa.Column("outputs", sa.BigInteger()),
        sa.Column("reported_micro_usd", sa.BigInteger()),
    )
    op.create_table(
        "inference_slot_releases",
        sa.Column(
            "reservation_id",
            sa.String(36),
            sa.ForeignKey("inference_reservations.id"),
            primary_key=True,
        ),
        sa.Column("policy_version", sa.String(64), nullable=False),
        sa.Column("quarantine_seconds", sa.Integer(), nullable=False),
        sa.Column("operator_reference", sa.String(128), nullable=False),
        sa.Column("offline_since", sa.DateTime(timezone=True), nullable=False),
        sa.Column("reason", sa.String(64), nullable=False),
        sa.Column("retained_tokens", sa.BigInteger(), nullable=False),
        sa.Column("retained_micro_usd", sa.BigInteger(), nullable=False),
        sa.Column("released_at", sa.DateTime(timezone=True), nullable=False),
    )


def downgrade() -> None:
    raise RuntimeError("Forward-only: retain slot-release audit")
