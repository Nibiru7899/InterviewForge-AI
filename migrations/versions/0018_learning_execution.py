"""Learning execution state and immutable event/provenance references."""

import sqlalchemy as sa
from alembic import op

revision = "0018_learning_execution"
down_revision = "0017_learning_plans"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "learning_cycles",
        sa.Column("id", sa.String(36), primary_key=True, nullable=False),
        sa.Column(
            "user_id", sa.String(36), sa.ForeignKey("users.id"), primary_key=False, nullable=False
        ),
        sa.Column("weekly_minutes", sa.Integer(), primary_key=False, nullable=False),
        sa.Column("active_slot", sa.Integer(), primary_key=False, nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), primary_key=False, nullable=False),
        sa.UniqueConstraint("user_id", "active_slot"),
    )
    op.create_index("ix_learning_cycles_user_id", "learning_cycles", ["user_id"], unique=False)
    op.create_table(
        "learning_journeys",
        sa.Column("id", sa.String(36), primary_key=True, nullable=False),
        sa.Column(
            "user_id", sa.String(36), sa.ForeignKey("users.id"), primary_key=False, nullable=False
        ),
        sa.Column(
            "cycle_id",
            sa.String(36),
            sa.ForeignKey("learning_cycles.id"),
            primary_key=False,
            nullable=False,
        ),
        sa.Column(
            "root_plan_id",
            sa.String(36),
            sa.ForeignKey("learning_plans.id"),
            primary_key=False,
            nullable=False,
        ),
        sa.Column(
            "current_plan_id",
            sa.String(36),
            sa.ForeignKey("learning_plans.id"),
            primary_key=False,
            nullable=False,
        ),
        sa.Column("active_slot", sa.Integer(), primary_key=False, nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), primary_key=False, nullable=False),
        sa.UniqueConstraint("cycle_id", "active_slot"),
        sa.UniqueConstraint("cycle_id", "root_plan_id"),
    )
    op.create_index(
        "ix_learning_journeys_cycle_id", "learning_journeys", ["cycle_id"], unique=False
    )
    op.create_index("ix_learning_journeys_user_id", "learning_journeys", ["user_id"], unique=False)
    op.create_table(
        "learning_tasks",
        sa.Column("id", sa.String(36), primary_key=True, nullable=False),
        sa.Column(
            "journey_id",
            sa.String(36),
            sa.ForeignKey("learning_journeys.id"),
            primary_key=False,
            nullable=False,
        ),
        sa.Column(
            "origin_plan_id",
            sa.String(36),
            sa.ForeignKey("learning_plans.id"),
            primary_key=False,
            nullable=False,
        ),
        sa.Column("action_key", sa.String(180), primary_key=False, nullable=False),
        sa.Column("state", sa.String(32), primary_key=False, nullable=False),
        sa.Column("spent_minutes", sa.Integer(), primary_key=False, nullable=False),
        sa.Column("reserved_minutes", sa.Integer(), primary_key=False, nullable=False),
        sa.Column("revision", sa.Integer(), primary_key=False, nullable=False),
        sa.UniqueConstraint("journey_id", "action_key"),
    )
    op.create_index("ix_learning_tasks_journey_id", "learning_tasks", ["journey_id"], unique=False)
    op.create_table(
        "learning_activities",
        sa.Column("id", sa.String(36), primary_key=True, nullable=False),
        sa.Column(
            "user_id", sa.String(36), sa.ForeignKey("users.id"), primary_key=False, nullable=False
        ),
        sa.Column(
            "task_id",
            sa.String(36),
            sa.ForeignKey("learning_tasks.id"),
            primary_key=False,
            nullable=True,
        ),
        sa.Column(
            "cycle_id",
            sa.String(36),
            sa.ForeignKey("learning_cycles.id"),
            primary_key=False,
            nullable=False,
        ),
        sa.Column(
            "plan_id",
            sa.String(36),
            sa.ForeignKey("learning_plans.id"),
            primary_key=False,
            nullable=False,
        ),
        sa.Column("request_key", sa.String(128), primary_key=False, nullable=False),
        sa.Column("request_hash", sa.String(64), primary_key=False, nullable=False),
        sa.Column("kind", sa.String(40), primary_key=False, nullable=False),
        sa.Column("minutes_delta", sa.Integer(), primary_key=False, nullable=False),
        sa.Column("encrypted_notes", sa.Text(), primary_key=False, nullable=False),
        sa.Column("reference_id", sa.String(36), primary_key=False, nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), primary_key=False, nullable=False),
        sa.UniqueConstraint("user_id", "request_key"),
    )
    op.create_index(
        "ix_learning_activities_cycle_id", "learning_activities", ["cycle_id"], unique=False
    )
    op.create_index(
        "ix_learning_activities_user_id", "learning_activities", ["user_id"], unique=False
    )
    op.create_table(
        "learning_attempts",
        sa.Column("id", sa.String(36), primary_key=True, nullable=False),
        sa.Column(
            "task_id",
            sa.String(36),
            sa.ForeignKey("learning_tasks.id"),
            primary_key=False,
            nullable=False,
        ),
        sa.Column(
            "plan_id",
            sa.String(36),
            sa.ForeignKey("learning_plans.id"),
            primary_key=False,
            nullable=False,
        ),
        sa.Column(
            "session_id",
            sa.String(36),
            sa.ForeignKey("assessment_sessions.id"),
            primary_key=False,
            nullable=False,
        ),
        sa.Column("purpose", sa.String(32), primary_key=False, nullable=False),
        sa.Column("encrypted_context", sa.Text(), primary_key=False, nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), primary_key=False, nullable=False),
        sa.UniqueConstraint("session_id"),
    )
    op.create_index("ix_learning_attempts_task_id", "learning_attempts", ["task_id"], unique=False)
    op.create_table(
        "learning_replan_events",
        sa.Column("id", sa.String(36), primary_key=True, nullable=False),
        sa.Column(
            "journey_id",
            sa.String(36),
            sa.ForeignKey("learning_journeys.id"),
            primary_key=False,
            nullable=False,
        ),
        sa.Column(
            "session_id",
            sa.String(36),
            sa.ForeignKey("assessment_sessions.id"),
            primary_key=False,
            nullable=False,
        ),
        sa.Column("fingerprint", sa.String(64), primary_key=False, nullable=False),
        sa.Column("status", sa.String(20), primary_key=False, nullable=False),
        sa.Column(
            "result_plan_id",
            sa.String(36),
            sa.ForeignKey("learning_plans.id"),
            primary_key=False,
            nullable=True,
        ),
        sa.Column("created_at", sa.DateTime(timezone=True), primary_key=False, nullable=False),
        sa.UniqueConstraint("journey_id", "fingerprint"),
    )
    op.create_index(
        "ix_learning_replan_events_journey_id",
        "learning_replan_events",
        ["journey_id"],
        unique=False,
    )
    op.create_table(
        "learning_plan_revisions",
        sa.Column(
            "plan_id",
            sa.String(36),
            sa.ForeignKey("learning_plans.id"),
            primary_key=True,
            nullable=False,
        ),
        sa.Column(
            "journey_id",
            sa.String(36),
            sa.ForeignKey("learning_journeys.id"),
            primary_key=False,
            nullable=False,
        ),
        sa.Column(
            "previous_plan_id",
            sa.String(36),
            sa.ForeignKey("learning_plans.id"),
            primary_key=False,
            nullable=True,
        ),
        sa.Column(
            "trigger_session_id",
            sa.String(36),
            sa.ForeignKey("assessment_sessions.id"),
            primary_key=False,
            nullable=True,
        ),
        sa.Column("encrypted_changes", sa.Text(), primary_key=False, nullable=False),
    )
    op.create_index(
        "ix_learning_plan_revisions_journey_id",
        "learning_plan_revisions",
        ["journey_id"],
        unique=False,
    )


def downgrade() -> None:
    raise RuntimeError("Forward-only: preserve learning activity and assessment history")
