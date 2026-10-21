import json

from fastapi import HTTPException
from sqlalchemy import delete, or_, select
from sqlalchemy.orm import Session

from app.application.candidate_context import anchor_payload
from app.application.learning import payload as learning_payload
from app.application.learning_privacy import delete_execution, export_execution
from app.application.project_context import session_project
from app.application.report_audit import reviewed_targeting
from app.auth.security import verify_password
from app.infrastructure.crypto import decrypt_bound, decrypt_text
from app.infrastructure.models import (
    AgentAttempt,
    AgentCall,
    AssessmentReport,
    AssessmentSession,
    CandidateProfile,
    CandidateTopicAnchor,
    ClarificationEvent,
    CompetencyEvidence,
    Consent,
    EvidenceContradiction,
    InferenceReservation,
    InterviewBlueprint,
    InterviewOperation,
    InterviewTurn,
    LearningPlan,
    LearningPlanAction,
    LearningPlanRequest,
    PlannerAction,
    QuestionSelectionDecision,
    Resume,
    ResumeProfileCache,
    ResumeProject,
    ResumeSpan,
    ResumeVersion,
    RevisionAttempt,
    RevisionBookmark,
    SessionCompetencyState,
    SkillMemory,
    TranscriptionResult,
    User,
    VoiceConsent,
    now,
)
from app.roles.catalog import get_role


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
        "hosted_budget_records": [
            {
                "id": row.id,
                "model_id": row.model_id,
                "state": row.state,
                "tokens_committed": row.tokens,
                "micro_usd_committed": row.micro_usd,
            }
            for row in db.scalars(
                select(InferenceReservation).where(InferenceReservation.user_id == user.id)
            )
        ],
        "account": {"id": user.id, "email": user.email, "created_at": user.created_at},
        "local_voice": {
            "enabled": bool(
                (voice_permission := db.get(VoiceConsent, user.id)) and voice_permission.enabled
            ),
            "transcripts": [
                {
                    "operation_id": cache.operation_id,
                    "expires_at": cache.expires_at,
                    "draft": json.loads(
                        decrypt_bound(
                            cache.encrypted_payload, f"asr:{user.id}:{cache.operation_id}"
                        )
                    ),
                }
                for cache in db.scalars(
                    select(TranscriptionResult)
                    .join(
                        InterviewOperation,
                        InterviewOperation.id == TranscriptionResult.operation_id,
                    )
                    .where(
                        InterviewOperation.session_id.in_(session_ids),
                        TranscriptionResult.expires_at > now(),
                    )
                )
                if cache.encrypted_payload
            ],
        },
        "contradictions": [
            {
                "id": item.id,
                "session_id": item.session_id,
                "competency_id": item.competency_id,
                "evidence_a_id": item.evidence_a_id,
                "evidence_b_id": item.evidence_b_id,
                "conflict_summary": decrypt_text(item.encrypted_conflict_summary),
                "status": item.status,
                "resolution_evidence_id": item.resolution_evidence_id,
                "created_at": item.created_at,
                "resolved_at": item.resolved_at,
            }
            for item in db.scalars(
                select(EvidenceContradiction).where(
                    EvidenceContradiction.session_id.in_(session_ids)
                )
            )
        ],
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
                "structured_resume": json.loads(
                    decrypt_bound(item.encrypted_structure, f"resume:{user.id}:{item.id}:structure")
                )
                if item.encrypted_structure
                else None,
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
        "profiles": [
            {
                "resume_version_id": item.resume_version_id,
                "profile": json.loads(decrypt_text(item.encrypted_payload)),
                "source": item.source,
            }
            for item in db.scalars(
                select(ResumeProfileCache).where(
                    ResumeProfileCache.resume_version_id.in_(version_ids)
                )
            )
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
                "job_description": decrypt_text(item.encrypted_job_description)
                if item.encrypted_job_description
                else None,
                "job_targeting": reviewed_targeting(
                    item, get_role(item.role_id) if item.role_id else None
                ),
                "created_at": item.created_at,
                "completed_at": item.completed_at,
                "project_context": session_project(db, item),
            }
            for item in sessions
        ],
        "turns": [
            {
                "id": item.id,
                "session_id": item.session_id,
                "sequence": item.sequence,
                "question": decrypt_text(item.encrypted_question),
                "answer": decrypt_text(item.encrypted_answer) if item.encrypted_answer else None,
                "evaluation_signals": item.follow_up_signals,
                "status": item.status,
            }
            for item in turns
        ],
        "candidate_topic_anchors": [
            anchor for session in sessions for anchor in anchor_payload(db, session)
        ],
        "operations": [
            {
                "id": item.id,
                "session_id": item.session_id,
                "kind": item.kind,
                "status": item.status,
                "created_at": item.created_at,
                "completed_at": item.completed_at,
            }
            for item in db.scalars(
                select(InterviewOperation).where(InterviewOperation.session_id.in_(session_ids))
            )
        ],
        "reports": [
            {
                "session_id": item.session_id,
                "facts": item.facts,
                "narrative": decrypt_text(item.encrypted_narrative),
            }
            for item in reports
        ],
        "revision_bookmarks": [
            item.turn_id
            for item in db.scalars(
                select(RevisionBookmark).where(RevisionBookmark.user_id == user.id)
            )
        ],
        "learning_plans": [
            learning_payload(db, item).model_dump()
            for item in db.scalars(select(LearningPlan).where(LearningPlan.user_id == user.id))
        ],
        "learning_execution": export_execution(db, user),
        "revision_attempts": [
            {
                "id": item.id,
                "turn_id": item.turn_id,
                "answer": decrypt_text(item.encrypted_answer),
                "created_at": item.created_at,
            }
            for item in db.scalars(
                select(RevisionAttempt).where(RevisionAttempt.user_id == user.id)
            )
        ],
    }


def delete_candidate_account(db: Session, user: User, password: str) -> bool:
    if not verify_password(password, user.password_hash):
        return False
    db.scalar(select(User).where(User.id == user.id).with_for_update())
    from app.application.voice import recover

    recover(db, user.id, force=True)
    db.flush()
    delete_execution(db, user)
    plan_ids = select(LearningPlan.id).where(LearningPlan.user_id == user.id)
    db.execute(delete(LearningPlanAction).where(LearningPlanAction.plan_id.in_(plan_ids)))
    db.execute(delete(LearningPlanRequest).where(LearningPlanRequest.user_id == user.id))
    db.execute(delete(LearningPlan).where(LearningPlan.user_id == user.id))
    session_ids = list(
        db.scalars(select(AssessmentSession.id).where(AssessmentSession.user_id == user.id))
    )
    if db.scalar(
        select(InterviewOperation.id).where(
            InterviewOperation.session_id.in_(session_ids), InterviewOperation.active_slot == 1
        )
    ):
        raise HTTPException(
            status_code=409, detail="Wait for interview processing before deleting your account"
        )
    resume_ids = list(db.scalars(select(Resume.id).where(Resume.user_id == user.id)))
    operation_ids = select(InterviewOperation.id).where(
        InterviewOperation.session_id.in_(session_ids)
    )
    db.execute(
        delete(TranscriptionResult).where(TranscriptionResult.operation_id.in_(operation_ids))
    )
    db.execute(delete(VoiceConsent).where(VoiceConsent.user_id == user.id))
    version_ids = (
        list(db.scalars(select(ResumeVersion.id).where(ResumeVersion.resume_id.in_(resume_ids))))
        if resume_ids
        else []
    )
    call_ids = select(AgentCall.id).where(
        or_(AgentCall.session_id.in_(session_ids), AgentCall.resume_version_id.in_(version_ids))
    )
    db.execute(delete(AgentAttempt).where(AgentAttempt.agent_call_id.in_(call_ids)))
    if session_ids:
        turn_ids = select(InterviewTurn.id).where(InterviewTurn.session_id.in_(session_ids))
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
            db.execute(delete(model).where(model.session_id.in_(session_ids)))
        db.execute(delete(AssessmentSession).where(AssessmentSession.id.in_(session_ids)))
    if version_ids:
        db.execute(
            delete(ResumeProfileCache).where(ResumeProfileCache.resume_version_id.in_(version_ids))
        )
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
