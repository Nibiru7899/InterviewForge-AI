"""Forward-only schema integrity, encrypted signals and authoritative consent."""

import json

import sqlalchemy as sa
from alembic import context, op
from app.infrastructure.crypto import encrypt_bound

revision = "0012_integrity_signals_consent"
down_revision = "0011_evidence_contradictions"
branch_labels = None
depends_on = None

REQUIRED = {
    "assessment_sessions": ("mode", "active_seconds", "question_budget", "time_budget_seconds"),
    "competency_evidence": ("criterion_id",),
    "evidence_contradictions": ("session_id",),
    "interview_turns": (
        "question_source",
        "question_intent",
        "difficulty",
        "generation_validation",
        "follow_up_signals",
    ),
    "question_selection_decisions": ("exclusions",),
    "resume_projects": ("extraction_source", "extraction_validation"),
    "session_competency_states": ("coverage_status", "highest_difficulty"),
}


def upgrade() -> None:
    if context.is_offline_mode():
        raise RuntimeError(
            "0012 requires online preflight and encrypted backfill with the existing key"
        )
    bind = op.get_bind()
    inspector = sa.inspect(bind)
    tables = {
        name: sa.Table(name, sa.MetaData(), autoload_with=bind)
        for name in inspector.get_table_names()
        if name != "alembic_version"
    }
    consent = tables["consents"]
    if bind.execute(
        sa.select(consent.c.user_id).group_by(consent.c.user_id).having(sa.func.count() > 1)
    ).first():
        raise RuntimeError(
            "Duplicate consent records: approved reconciliation required before 0012"
        )
    for name, columns in REQUIRED.items():
        for column in columns:
            if bind.execute(
                sa.select(tables[name].c[column]).where(tables[name].c[column].is_(None)).limit(1)
            ).first():
                raise RuntimeError(
                    f"Historical NULL in {name}.{column}; approved remediation required"
                )
    for name, table in tables.items():
        for fk in table.foreign_keys:
            parent = tables[fk.column.table.name]
            if bind.execute(
                sa.select(table.c[fk.parent.name])
                .where(
                    table.c[fk.parent.name].is_not(None),
                    ~sa.exists(
                        sa.select(1).where(parent.c[fk.column.name] == table.c[fk.parent.name])
                    ),
                )
                .limit(1)
            ).first():
                raise RuntimeError(
                    f"Historical orphan in {name}.{fk.parent.name}; approved remediation required"
                )
    sessions, projects = tables["assessment_sessions"], tables["resume_projects"]
    if bind.execute(
        sa.select(sessions.c.id)
        .where(
            sessions.c.selected_project_id.is_not(None),
            ~sa.exists(sa.select(1).where(projects.c.id == sessions.c.selected_project_id)),
        )
        .limit(1)
    ).first():
        raise RuntimeError("Historical orphan selected project; approved remediation required")
    # Encrypt before DDL. Invalid legacy objects fail safely without logging their text.
    turns = tables["interview_turns"]
    encrypted = []
    for row in bind.execute(
        sa.select(turns.c.id, turns.c.session_id, turns.c.follow_up_signals)
    ).mappings():
        value = row["follow_up_signals"]
        if not isinstance(value, dict):
            raise RuntimeError(
                "Historical signals must be JSON objects; approved remediation required"
            )
        encrypted.append(
            (
                row["id"],
                encrypt_bound(
                    json.dumps(value), context=f"turn:{row['id']}:{row['session_id']}:signals"
                ),
            )
        )
    op.add_column(
        "interview_turns", sa.Column("encrypted_follow_up_signals", sa.Text(), nullable=True)
    )
    updated_turns = sa.Table("interview_turns", sa.MetaData(), autoload_with=bind)
    for turn_id, ciphertext in encrypted:
        bind.execute(
            updated_turns.update()
            .where(updated_turns.c.id == turn_id)
            .values(
                encrypted_follow_up_signals=ciphertext,
                follow_up_signals={},
            )
        )
    with op.batch_alter_table("consents") as batch:
        batch.add_column(sa.Column("revision", sa.Integer(), nullable=False, server_default="1"))
        batch.create_unique_constraint("uq_consents_user_id", ["user_id"])
    for name, columns in REQUIRED.items():
        types = {column["name"]: column["type"] for column in inspector.get_columns(name)}
        with op.batch_alter_table(name) as batch:
            for column in columns:
                batch.alter_column(column, existing_type=types[column], nullable=False)
            if name == "assessment_sessions" and bind.dialect.name == "sqlite":
                batch.create_foreign_key(
                    "fk_assessment_sessions_selected_project_id",
                    "resume_projects",
                    ["selected_project_id"],
                    ["id"],
                )


def downgrade() -> None:
    raise RuntimeError(
        "0012 is forward-only: downgrade would restore plaintext and weaken consent integrity"
    )
