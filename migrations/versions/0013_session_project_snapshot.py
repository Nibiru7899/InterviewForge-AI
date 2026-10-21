"""New sessions freeze encrypted project grounding; legacy reports are untouched."""

import json

import sqlalchemy as sa
from alembic import context, op
from app.infrastructure.crypto import encrypt_bound
from app.infrastructure.models import AssessmentSession, Resume, ResumeProject, ResumeVersion
from app.resumes.projects import project_payload
from sqlalchemy.orm import Session

revision = "0013_session_project_snapshot"
down_revision = "0012_integrity_signals_consent"
branch_labels = None
depends_on = None


def upgrade() -> None:
    if context.is_offline_mode():
        raise RuntimeError("0013 requires online legacy context validation and the existing key")
    op.add_column("assessment_sessions", sa.Column("encrypted_project_snapshot", sa.Text()))
    op.add_column("interview_operations", sa.Column("queued_at", sa.DateTime(timezone=True)))
    with Session(bind=op.get_bind()) as db:
        for session in db.scalars(
            sa.select(AssessmentSession).where(AssessmentSession.selected_project_id.is_not(None))
        ):
            project = db.get(ResumeProject, session.selected_project_id)
            version = db.get(ResumeVersion, project.resume_version_id) if project else None
            resume = db.get(Resume, version.resume_id) if version else None
            if project and (
                project.resume_version_id != session.resume_version_id
                or not resume
                or resume.user_id != session.user_id
            ):
                raise RuntimeError(
                    "Legacy project ownership mismatch; approved remediation required"
                )
            # Historical original revisions cannot be inferred. Freeze the known
            # confirmed context with explicit provenance, or lock unknown context.
            payload = (
                {**project_payload(project), "snapshot_origin": "legacy_current_at_upgrade"}
                if project and project.is_confirmed
                else {
                    "context_unavailable": True,
                    "snapshot_origin": "legacy_unavailable_at_upgrade",
                }
            )
            ciphertext = encrypt_bound(
                json.dumps(payload),
                context=f"project:{session.user_id}:{session.id}:{session.selected_project_id}",
            )
            db.execute(
                sa.update(AssessmentSession)
                .where(AssessmentSession.id == session.id)
                .values(encrypted_project_snapshot=ciphertext)
            )


def downgrade() -> None:
    raise RuntimeError("Snapshot migration is forward-only; preserve frozen candidate context")
