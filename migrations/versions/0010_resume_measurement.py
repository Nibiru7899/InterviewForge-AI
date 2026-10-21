"""Preserve extraction layout and reviewed structured resumes without changing historical rows."""

import sqlalchemy as sa
from alembic import context, op

revision = "0010_resume_measurement"
down_revision = "0009_phase3_targeting"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("interview_operations", sa.Column("lease_owner", sa.String(36), nullable=True))
    op.add_column(
        "interview_operations",
        sa.Column("lease_expires_at", sa.DateTime(timezone=True), nullable=True),
    )
    for name in ("schema_valid", "application_accepted", "fallback_used"):
        op.add_column("agent_calls", sa.Column(name, sa.Boolean(), nullable=True))
    op.add_column("agent_calls", sa.Column("http_status", sa.Integer(), nullable=True))
    op.add_column("resumes", sa.Column("encrypted_extraction", sa.Text(), nullable=True))
    op.add_column("resume_versions", sa.Column("encrypted_structure", sa.Text(), nullable=True))
    op.add_column("assessment_reports", sa.Column("encrypted_facts", sa.Text(), nullable=True))
    if not context.is_offline_mode():
        import json

        from app.infrastructure.crypto import encrypt_bound

        reports = sa.table(
            "assessment_reports",
            sa.column("id", sa.String),
            sa.column("session_id", sa.String),
            sa.column("facts", sa.JSON),
            sa.column("encrypted_facts", sa.Text),
        )
        connection = op.get_bind()
        for row in connection.execute(
            sa.select(reports.c.id, reports.c.session_id, reports.c.facts)
        ).mappings():
            connection.execute(
                reports.update()
                .where(reports.c.id == row["id"])
                .values(
                    encrypted_facts=encrypt_bound(
                        json.dumps(row["facts"]), f"report:{row['id']}:{row['session_id']}:facts"
                    ),
                    facts={},
                )
            )


def downgrade() -> None:
    op.drop_column("interview_operations", "lease_expires_at")
    op.drop_column("interview_operations", "lease_owner")
    for name in ("schema_valid", "application_accepted", "fallback_used", "http_status"):
        op.drop_column("agent_calls", name)
    if not context.is_offline_mode():
        import json

        from app.infrastructure.crypto import decrypt_bound

        reports = sa.table(
            "assessment_reports",
            sa.column("id", sa.String),
            sa.column("session_id", sa.String),
            sa.column("facts", sa.JSON),
            sa.column("encrypted_facts", sa.Text),
        )
        connection = op.get_bind()
        for row in connection.execute(sa.select(reports)).mappings():
            if row["encrypted_facts"]:
                connection.execute(
                    reports.update()
                    .where(reports.c.id == row["id"])
                    .values(
                        facts=json.loads(
                            decrypt_bound(
                                row["encrypted_facts"],
                                f"report:{row['id']}:{row['session_id']}:facts",
                            )
                        )
                    )
                )
    op.drop_column("assessment_reports", "encrypted_facts")
    op.drop_column("resume_versions", "encrypted_structure")
    op.drop_column("resumes", "encrypted_extraction")
