from fastapi import HTTPException, status
from sqlalchemy.orm import Session

from app.assessment.policies import InterviewPolicy
from app.assessment.project_dimensions import PROJECT_DIMENSIONS
from app.infrastructure.models import AssessmentSession, Resume, SessionCompetencyState, User
from app.resumes.projects import owned_project
from app.roles.catalog import RoleDefinition, get_role


def create_assessment_session(
    db: Session,
    user: User,
    resume_id: str,
    role_id: str | None,
    policy: str,
    mode: str = "adaptive_role",
    project_id: str | None = None,
    parent_session_id: str | None = None,
    target_competency_ids: list[str] | None = None,
) -> tuple[AssessmentSession, RoleDefinition | None]:
    if mode not in {"adaptive_role", "project_deep_dive", "skill_gap_focus"}:
        raise HTTPException(status_code=422, detail="Unsupported interview mode")
    role = get_role(role_id) if role_id else None
    if mode != "project_deep_dive" and role is None:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail="Unknown active role"
        )
    if mode == "project_deep_dive" and role_id is not None:
        raise HTTPException(status_code=422, detail="Project mode does not accept a role")
    try:
        selected_policy = InterviewPolicy(policy)
    except ValueError as error:
        raise HTTPException(status_code=422, detail="Unsupported policy") from error
    resume = db.get(Resume, resume_id)
    if resume is None or resume.user_id != user.id:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Confirmed resume not found"
        )
    if resume.confirmed_version_id is None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT, detail="Resume must be confirmed first"
        )
    targets = target_competency_ids or []
    active_ids = {item.id for item in role.competencies} if role else set()
    if mode == "skill_gap_focus" and (len(targets) != 1 or targets[0] not in active_ids):
        raise HTTPException(
            status_code=422, detail="Focused practice requires one active competency"
        )
    project = None
    if mode == "project_deep_dive":
        if project_id is None:
            raise HTTPException(status_code=422, detail="Project mode requires a project")
        project = owned_project(db, user, project_id)
        if project.resume_version_id != resume.confirmed_version_id or not project.is_confirmed:
            raise HTTPException(
                status_code=409, detail="Select a confirmed project from this resume"
            )
    session = AssessmentSession(
        user_id=user.id,
        resume_version_id=resume.confirmed_version_id,
        role_id=role.id if role else None,
        role_version=role.version if role else None,
        policy=selected_policy.value,
        mode=mode,
        selected_project_id=project.id if project else None,
        parent_session_id=parent_session_id,
        target_competency_ids=targets,
        status="ready",
        question_budget=5
        if mode == "skill_gap_focus"
        else 7
        if mode == "project_deep_dive"
        else 12,
        time_budget_seconds=1200
        if mode == "skill_gap_focus"
        else 1500
        if mode == "project_deep_dive"
        else 2700,
    )
    db.add(session)
    db.flush()
    dimensions = role.competencies if role else PROJECT_DIMENSIONS
    for competency in dimensions:
        db.add(
            SessionCompetencyState(
                session_id=session.id,
                competency_id=competency.id,
                competency_version=competency.version,
                role_importance=competency.importance,
                mastery=0.5,
                uncertainty=1.0,
            )
        )
    db.commit()
    db.refresh(session)
    return session, role
