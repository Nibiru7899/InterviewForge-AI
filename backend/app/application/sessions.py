import json

from fastapi import HTTPException, status
from sqlalchemy import delete, or_, select
from sqlalchemy.orm import Session

from app.application.job_targeting import map_job_description
from app.application.project_context import freeze_project
from app.assessment.policies import InterviewPolicy
from app.assessment.project_dimensions import PROJECT_DIMENSIONS
from app.infrastructure.crypto import encrypt_bound, encrypt_text
from app.infrastructure.models import (
    AgentAttempt,
    AgentCall,
    AssessmentReport,
    AssessmentSession,
    CandidateProfile,
    CandidateTopicAnchor,
    ClarificationEvent,
    CompetencyEvidence,
    EvidenceContradiction,
    InterviewBlueprint,
    InterviewOperation,
    InterviewTurn,
    LearningAttempt,
    LearningPlan,
    LearningPlanRevision,
    LearningReplanEvent,
    PlannerAction,
    QuestionSelectionDecision,
    Resume,
    RevisionAttempt,
    RevisionBookmark,
    SessionCompetencyState,
    TranscriptionResult,
    User,
)
from app.resumes.projects import owned_project
from app.roles.catalog import RoleDefinition, get_role


def create_assessment_session(
    db: Session,
    user: User,
    resume_id: str | None,
    role_id: str | None,
    policy: str,
    mode: str = "adaptive_role",
    project_id: str | None = None,
    parent_session_id: str | None = None,
    target_competency_ids: list[str] | None = None,
    job_description: str | None = None,
    job_target_digest: str | None = None,
    commit: bool = True,
) -> tuple[AssessmentSession, RoleDefinition | None]:
    if mode not in {"adaptive_role", "project_deep_dive", "skill_gap_focus", "combined_adaptive"}:
        raise HTTPException(status_code=422, detail="Unsupported interview mode")
    role = get_role(role_id) if role_id else None
    if mode != "project_deep_dive" and role is None:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail="Unknown active role"
        )
    if mode == "project_deep_dive" and role_id is not None:
        raise HTTPException(status_code=422, detail="Project mode does not accept a role")
    if job_description and role is None:
        raise HTTPException(status_code=422, detail="Job targeting requires a role interview")
    targeting = map_job_description(job_description, role) if job_description and role else {}
    if job_target_digest and targeting.get("digest") != job_target_digest:
        raise HTTPException(
            status_code=409, detail="Job mapping changed; preview and confirm it again"
        )
    multipliers = targeting.get("multipliers", {})
    assert isinstance(multipliers, dict)
    try:
        selected_policy = InterviewPolicy(policy)
    except ValueError as error:
        raise HTTPException(status_code=422, detail="Unsupported policy") from error
    resume = db.get(Resume, resume_id) if resume_id else None
    if resume_id and (resume is None or resume.user_id != user.id):
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Confirmed resume not found"
        )
    if resume is not None and resume.confirmed_version_id is None:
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
    if mode in {"project_deep_dive", "combined_adaptive"}:
        if resume is None:
            raise HTTPException(status_code=422, detail="Project mode requires a confirmed resume")
        if project_id is None:
            raise HTTPException(status_code=422, detail="Project mode requires a project")
        project = owned_project(db, user, project_id)
        if project.resume_version_id != resume.confirmed_version_id or not project.is_confirmed:
            raise HTTPException(
                status_code=409, detail="Select a confirmed project from this resume"
            )
    session = AssessmentSession(
        user_id=user.id,
        resume_version_id=resume.confirmed_version_id if resume else None,
        role_id=role.id if role else None,
        role_version=role.version if role else None,
        policy=selected_policy.value,
        mode=mode,
        selected_project_id=project.id if project else None,
        parent_session_id=parent_session_id,
        target_competency_ids=targets,
        encrypted_job_description=encrypt_text(job_description) if job_description else None,
        # Requirement text is kept encrypted, not in the public metadata snapshot.
        job_targeting={
            key: targeting[key]
            for key in (
                "version",
                "multipliers",
                "required_topic_ids",
                "preferred_topic_ids",
                "method",
                "digest",
                "target_depths",
            )
            if key in targeting
        },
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
    if targeting:
        session.job_targeting = {
            **session.job_targeting,
            "snapshot_id": session.id,
            "confirmation": "reviewed_digest"
            if job_target_digest
            else "legacy_submitted_description",
            "encrypted_review": encrypt_bound(
                json.dumps(targeting), f"target:{user.id}:{session.id}"
            ),
        }
    if project is not None:
        freeze_project(session, project)
    dimensions = role.competencies if role else PROJECT_DIMENSIONS
    for competency in dimensions:
        db.add(
            SessionCompetencyState(
                session_id=session.id,
                competency_id=competency.id,
                competency_version=competency.version,
                role_importance=competency.importance * multipliers.get(competency.id, 1.0),
                mastery=0.5,
                uncertainty=1.0,
            )
        )
    if commit:
        db.commit()
        db.refresh(session)
    else:
        db.flush()
    return session, role


def delete_assessment_session(db: Session, user: User, session_id: str) -> None:
    """Permanently remove one of the caller's interviews with all of its records.

    Hosted-spend ledger rows are retained: they are accounting records that reference
    the account, never the interview, so deletion cannot change a balance or a hold.
    """
    session = db.get(AssessmentSession, session_id)
    if session is None or session.user_id != user.id:
        raise HTTPException(status_code=404, detail="Session not found")
    if db.scalar(
        select(InterviewOperation.id).where(
            InterviewOperation.session_id == session_id, InterviewOperation.active_slot == 1
        )
    ):
        raise HTTPException(
            status_code=409, detail="Wait for interview processing to finish before deleting"
        )
    linked = (
        db.scalar(
            select(LearningPlan.id).where(
                or_(
                    LearningPlan.assessment_id == session_id,
                    LearningPlan.target_session_id == session_id,
                )
            )
        )
        or db.scalar(select(LearningAttempt.id).where(LearningAttempt.session_id == session_id))
        or db.scalar(
            select(LearningReplanEvent.id).where(LearningReplanEvent.session_id == session_id)
        )
        or db.scalar(
            select(LearningPlanRevision.plan_id).where(
                LearningPlanRevision.trigger_session_id == session_id
            )
        )
    )
    if linked:
        raise HTTPException(
            status_code=409,
            detail="This interview is used by a learning plan; delete the plan first",
        )
    operation_ids = select(InterviewOperation.id).where(InterviewOperation.session_id == session_id)
    turn_ids = select(InterviewTurn.id).where(InterviewTurn.session_id == session_id)
    call_ids = select(AgentCall.id).where(AgentCall.session_id == session_id)
    db.execute(
        delete(TranscriptionResult).where(TranscriptionResult.operation_id.in_(operation_ids))
    )
    db.execute(delete(AgentAttempt).where(AgentAttempt.agent_call_id.in_(call_ids)))
    db.execute(delete(RevisionAttempt).where(RevisionAttempt.turn_id.in_(turn_ids)))
    db.execute(delete(RevisionBookmark).where(RevisionBookmark.turn_id.in_(turn_ids)))
    for model in (
        CandidateTopicAnchor,
        EvidenceContradiction,
        InterviewOperation,
        AgentCall,
        AssessmentReport,
        CandidateProfile,
        ClarificationEvent,
        CompetencyEvidence,
        InterviewBlueprint,
        PlannerAction,
        QuestionSelectionDecision,
        SessionCompetencyState,
        InterviewTurn,
    ):
        db.execute(delete(model).where(model.session_id == session_id))
    db.execute(delete(AssessmentSession).where(AssessmentSession.id == session_id))
    db.commit()
