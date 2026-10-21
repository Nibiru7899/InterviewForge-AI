"""Frozen owner-scoped assessment lineage; no candidate-wide evidence expansion."""

import json

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.infrastructure.crypto import decrypt_bound
from app.infrastructure.models import (
    AssessmentSession,
    CompetencyEvidence,
    EvidenceContradiction,
    InterviewTurn,
    LearningActivity,
    LearningAttempt,
    LearningJourney,
    LearningTask,
)


def source_sessions(db: Session, session: AssessmentSession) -> list[str]:
    attempt = db.scalar(select(LearningAttempt).where(LearningAttempt.session_id == session.id))
    if not session.learning_purpose or attempt is None:
        return [session.id]
    context = json.loads(
        decrypt_bound(attempt.encrypted_context, f"learning-attempt:{session.user_id}:{attempt.id}")
    )
    ids = context.get("source_session_ids", [])
    return list(
        db.scalars(
            select(AssessmentSession.id).where(
                AssessmentSession.id.in_([*ids, session.id]),
                AssessmentSession.user_id == session.user_id,
                AssessmentSession.role_id == session.role_id,
            )
        )
    )


def resolved_conflicts(db: Session, journey_id: str) -> set[str]:
    tasks = select(LearningTask.id).where(LearningTask.journey_id == journey_id)
    return {
        str(a.reference_id)
        for a in db.scalars(
            select(LearningActivity).where(
                LearningActivity.task_id.in_(tasks), LearningActivity.kind == "conflict_resolved"
            )
        )
    }


def prior_conflicts(
    db: Session, session: AssessmentSession, competency_id: str
) -> list[EvidenceContradiction]:
    attempt = db.scalar(select(LearningAttempt).where(LearningAttempt.session_id == session.id))
    if not session.learning_purpose or attempt is None:
        return []
    task = db.get(LearningTask, attempt.task_id)
    assert task is not None
    resolved = resolved_conflicts(db, task.journey_id)
    return [
        row
        for row in db.scalars(
            select(EvidenceContradiction).where(
                EvidenceContradiction.session_id.in_(source_sessions(db, session)),
                EvidenceContradiction.session_id != session.id,
                EvidenceContradiction.competency_id == competency_id,
                EvidenceContradiction.status != "RESOLVED",
            )
        )
        if row.id not in resolved
        and all(
            db.scalar(
                select(InterviewTurn.id)
                .join(CompetencyEvidence, CompetencyEvidence.turn_id == InterviewTurn.id)
                .where(
                    CompetencyEvidence.id == evidence_id,
                    InterviewTurn.assessment_objective["subtopic_id"].as_string()
                    == session.learning_topic_id,
                )
            )
            is not None
            for evidence_id in (row.evidence_a_id, row.evidence_b_id)
        )
    ]


def record_resolution(
    db: Session, session: AssessmentSession, conflict: EvidenceContradiction, evidence_id: str
) -> None:
    from app.application.learning_execution import record, request_marker, required
    from app.infrastructure.models import User

    attempt = db.scalar(select(LearningAttempt).where(LearningAttempt.session_id == session.id))
    assert attempt is not None
    task = required(db, LearningTask, attempt.task_id)
    journey = required(db, LearningJourney, task.journey_id)
    user = required(db, User, journey.user_id)
    body = {"conflict_id": conflict.id, "evidence_id": evidence_id, "session_id": session.id}
    key = f"resolution:{attempt.id}:{conflict.id}"
    if not request_marker(db, user, key, body):
        record(
            db,
            user,
            journey,
            key,
            body,
            "conflict_resolved",
            task,
            notes=json.dumps(body),
            reference=conflict.id,
        )
        db.flush()


def studied_texts(db: Session, session: AssessmentSession) -> list[str]:
    if session.learning_purpose != "learning_reassessment":
        return []
    attempt = db.scalar(select(LearningAttempt).where(LearningAttempt.session_id == session.id))
    if attempt is None:
        return []
    context = json.loads(
        decrypt_bound(attempt.encrypted_context, f"learning-attempt:{session.user_id}:{attempt.id}")
    )
    return [str(text) for text in context.get("study_instructions", [])]


def prerequisites_met(db: Session, session: AssessmentSession) -> bool:
    if not session.learning_purpose:
        return False
    attempt = db.scalar(select(LearningAttempt).where(LearningAttempt.session_id == session.id))
    if attempt is None:
        return False
    context = json.loads(
        decrypt_bound(attempt.encrypted_context, f"learning-attempt:{session.user_id}:{attempt.id}")
    )
    return context.get("prerequisites_met") is True
