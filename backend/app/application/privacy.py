import json

from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from app.auth.security import verify_password
from app.infrastructure.crypto import decrypt_text
from app.infrastructure.models import (
    AgentCall,
    AssessmentReport,
    AssessmentSession,
    CandidateProfile,
    ClarificationEvent,
    CompetencyEvidence,
    Consent,
    InterviewBlueprint,
    InterviewTurn,
    PlannerAction,
    QuestionSelectionDecision,
    Resume,
    ResumeProject,
    ResumeSpan,
    ResumeVersion,
    SessionCompetencyState,
    SkillMemory,
    User,
)


def export_candidate_data(db: Session, user: User) -> dict[str, object]:
    resumes = list(db.scalars(select(Resume).where(Resume.user_id == user.id)))
    sessions = list(
        db.scalars(select(AssessmentSession).where(AssessmentSession.user_id == user.id))
    )
    resume_ids = [item.id for item in resumes]
    versions = (
        list(db.scalars(select(ResumeVersion).where(ResumeVersion.resume_id.in_(resume_ids))))
        if resume_ids
        else []
    )
    version_ids = [item.id for item in versions]
    projects = (
        list(
            db.scalars(
                select(ResumeProject).where(ResumeProject.resume_version_id.in_(version_ids))
            )
        )
        if version_ids
        else []
    )
    session_ids = [item.id for item in sessions]
    turns = (
        list(db.scalars(select(InterviewTurn).where(InterviewTurn.session_id.in_(session_ids))))
        if session_ids
        else []
    )
    reports = (
        list(
            db.scalars(select(AssessmentReport).where(AssessmentReport.session_id.in_(session_ids)))
        )
        if session_ids
        else []
    )
    return {
        "account": {"id": user.id, "email": user.email, "created_at": user.created_at},
        "resumes": [
            {
                "id": item.id,
                "filename": item.original_filename,
                "confirmed_version_id": item.confirmed_version_id,
            }
            for item in resumes
        ],
        "resume_versions": [
            {
                "id": item.id,
                "resume_id": item.resume_id,
                "redacted_text": decrypt_text(item.encrypted_redacted_text),
                "confirmed_at": item.confirmed_at,
            }
            for item in versions
        ],
        "projects": [
            {
                "id": item.id,
                "resume_version_id": item.resume_version_id,
                "details": json.loads(decrypt_text(item.encrypted_payload)),
                "source_span_ids": item.source_span_ids,
                "is_confirmed": item.is_confirmed,
            }
            for item in projects
        ],
        "sessions": [
            {
                "id": item.id,
                "role_id": item.role_id,
                "status": item.status,
                "mode": item.mode,
                "selected_project_id": item.selected_project_id,
                "parent_session_id": item.parent_session_id,
                "target_competency_ids": item.target_competency_ids,
                "created_at": item.created_at,
                "completed_at": item.completed_at,
            }
            for item in sessions
        ],
        "turns": [
            {
                "session_id": item.session_id,
                "sequence": item.sequence,
                "question": decrypt_text(item.encrypted_question),
                "answer": decrypt_text(item.encrypted_answer) if item.encrypted_answer else None,
                "status": item.status,
            }
            for item in turns
        ],
        "reports": [
            {
                "session_id": item.session_id,
                "facts": item.facts,
                "narrative": decrypt_text(item.encrypted_narrative),
            }
            for item in reports
        ],
    }


def delete_candidate_account(db: Session, user: User, password: str) -> bool:
    if not verify_password(password, user.password_hash):
        return False
    session_ids = list(
        db.scalars(select(AssessmentSession.id).where(AssessmentSession.user_id == user.id))
    )
    resume_ids = list(db.scalars(select(Resume.id).where(Resume.user_id == user.id)))
    version_ids = (
        list(db.scalars(select(ResumeVersion.id).where(ResumeVersion.resume_id.in_(resume_ids))))
        if resume_ids
        else []
    )
    if session_ids:
        for model in (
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
            db.execute(delete(model).where(model.session_id.in_(session_ids)))
        db.execute(delete(AssessmentSession).where(AssessmentSession.id.in_(session_ids)))
    if version_ids:
        db.execute(delete(AgentCall).where(AgentCall.resume_version_id.in_(version_ids)))
        db.execute(delete(ResumeProject).where(ResumeProject.resume_version_id.in_(version_ids)))
        db.execute(delete(ResumeSpan).where(ResumeSpan.resume_version_id.in_(version_ids)))
    if resume_ids:
        db.execute(delete(ResumeVersion).where(ResumeVersion.resume_id.in_(resume_ids)))
        db.execute(delete(Resume).where(Resume.id.in_(resume_ids)))
    db.execute(delete(SkillMemory).where(SkillMemory.user_id == user.id))
    db.execute(delete(Consent).where(Consent.user_id == user.id))
    db.delete(user)
    db.commit()
    return True
