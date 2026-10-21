"""Session grounding is frozen at creation, not reconstructed from later edits."""

import json

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.infrastructure.crypto import decrypt_bound, encrypt_bound
from app.infrastructure.models import AssessmentSession, Resume, ResumeProject, ResumeVersion
from app.resumes.projects import project_payload


def freeze_project(session: AssessmentSession, project: ResumeProject) -> None:
    if session.encrypted_project_snapshot is not None:
        raise ValueError("Session project context is immutable")
    session.encrypted_project_snapshot = encrypt_bound(
        json.dumps(
            {**project_payload(project), "snapshot_origin": "confirmed_at_session_creation"}
        ),
        context=f"project:{session.user_id}:{session.id}:{project.id}",
    )


def session_project(
    db: Session,
    session: AssessmentSession,
    *,
    require_confirmed: bool = False,
    legacy_projects: dict[str, ResumeProject] | None = None,
) -> dict[str, object] | None:
    if session.encrypted_project_snapshot:
        value = json.loads(
            decrypt_bound(
                session.encrypted_project_snapshot,
                context=f"project:{session.user_id}:{session.id}:{session.selected_project_id}",
            )
        )
        if not isinstance(value, dict):
            raise ValueError("Invalid session project context")
        if value.get("context_unavailable"):
            return None
        return value
    if session.selected_project_id is None:
        return None
    # Legacy sessions lack their original revision. Read owned legacy context,
    # but never pretend a later edit reconstructs original historical facts.
    project = (
        legacy_projects.get(session.selected_project_id)
        if legacy_projects is not None
        else db.scalar(
            select(ResumeProject)
            .join(ResumeVersion)
            .join(Resume)
            .where(
                ResumeProject.id == session.selected_project_id,
                ResumeProject.resume_version_id == session.resume_version_id,
                Resume.user_id == session.user_id,
            )
        )
    )
    if (
        project is None
        or project.resume_version_id != session.resume_version_id
        or (require_confirmed and not project.is_confirmed)
    ):
        return None
    return project_payload(project)
