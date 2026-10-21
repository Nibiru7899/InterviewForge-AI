"""Candidate-only revision views reuse immutable interview turns."""

from datetime import UTC, date, datetime, timedelta

from fastapi import HTTPException
from sqlalchemy import func, or_, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.api.schemas import RevisionAttemptResponse, RevisionQuestionResponse
from app.infrastructure.crypto import decrypt_text, encrypt_text
from app.infrastructure.models import (
    AssessmentSession,
    CompetencyEvidence,
    InterviewTurn,
    Resume,
    ResumeProject,
    ResumeVersion,
    RevisionAttempt,
    RevisionBookmark,
    User,
)
from app.roles.catalog import get_role


def owned_turn(db: Session, user: User, turn_id: str) -> tuple[InterviewTurn, AssessmentSession]:
    row = db.execute(
        select(InterviewTurn, AssessmentSession)
        .join(AssessmentSession)
        .where(
            InterviewTurn.id == turn_id,
            AssessmentSession.user_id == user.id,
        )
    ).first()
    if row is None:
        raise HTTPException(status_code=404, detail="Revision question not found")
    return row[0], row[1]


def revision_payload(
    db: Session,
    turn: InterviewTurn,
    session: AssessmentSession,
    *,
    evidence: list[CompetencyEvidence] | None = None,
    attempts: list[RevisionAttempt] | None = None,
    bookmarked: bool | None = None,
    legacy_projects: dict[str, ResumeProject] | None = None,
) -> RevisionQuestionResponse:
    from app.application.project_context import session_project

    role = get_role(session.role_id) if session.role_id else None
    project = session_project(db, session, legacy_projects=legacy_projects)
    title = str(project.get("name", "Project")) if project else role.name if role else "Interview"
    evidence = (
        evidence
        if evidence is not None
        else (
            list(
                db.scalars(
                    select(CompetencyEvidence)
                    .where(
                        CompetencyEvidence.turn_id == turn.id,
                        CompetencyEvidence.criterion_id != "aggregate",
                    )
                    .order_by(CompetencyEvidence.created_at, CompetencyEvidence.id)
                )
            )
            if session.status == "completed"
            else []
        )
    )
    attempts = (
        attempts
        if attempts is not None
        else list(
            db.scalars(
                select(RevisionAttempt)
                .where(RevisionAttempt.turn_id == turn.id)
                .order_by(RevisionAttempt.created_at, RevisionAttempt.id)
            )
        )
    )
    return RevisionQuestionResponse(
        turn_id=turn.id,
        session_id=session.id,
        display_title=title,
        role_id=session.role_id,
        project_id=session.selected_project_id,
        topic=str(turn.assessment_objective.get("subtopic", turn.primary_competency_id)),
        question=decrypt_text(turn.encrypted_question),
        answer=decrypt_text(turn.encrypted_answer) if turn.encrypted_answer else None,
        asked_at=turn.asked_at,
        bookmarked=bookmarked
        if bookmarked is not None
        else db.get(RevisionBookmark, turn.id) is not None,
        evaluation_status="available"
        if evidence
        else "available_after_completion"
        if session.status != "completed"
        else "insufficient_evidence",
        feedback=list(dict.fromkeys(decrypt_text(item.encrypted_quote) for item in evidence)),
        attempts=[
            RevisionAttemptResponse(
                id=item.id, answer=decrypt_text(item.encrypted_answer), created_at=item.created_at
            )
            for item in attempts
        ],
        can_practice=session.status == "completed",
    )


def list_revision(
    db: Session,
    user: User,
    session_id: str | None,
    role_id: str | None,
    project_id: str | None,
    topic: str | None,
    since: date | None,
    until: date | None,
    bookmarked: bool,
    limit: int,
    offset: int,
) -> list[RevisionQuestionResponse]:
    query = (
        select(InterviewTurn, AssessmentSession)
        .join(AssessmentSession)
        .where(AssessmentSession.user_id == user.id)
    )
    for value, column in (
        (session_id, AssessmentSession.id),
        (role_id, AssessmentSession.role_id),
        (project_id, AssessmentSession.selected_project_id),
    ):
        if value:
            query = query.where(column == value)
    if topic:
        query = query.where(
            or_(
                func.lower(InterviewTurn.primary_competency_id).contains(
                    topic.casefold(), autoescape=True
                ),
                func.lower(InterviewTurn.assessment_objective["subtopic_id"].as_string()).contains(
                    topic.casefold(), autoescape=True
                ),
                func.lower(InterviewTurn.assessment_objective["subtopic"].as_string()).contains(
                    topic.casefold(), autoescape=True
                ),
            )
        )
    if since:
        query = query.where(
            InterviewTurn.asked_at >= datetime.combine(since, datetime.min.time(), UTC)
        )
    if until:
        query = query.where(
            InterviewTurn.asked_at
            < datetime.combine(until + timedelta(days=1), datetime.min.time(), UTC)
        )
    if bookmarked:
        query = query.join(RevisionBookmark, RevisionBookmark.turn_id == InterviewTurn.id)
    rows = list(
        db.execute(
            query.order_by(InterviewTurn.asked_at.desc(), InterviewTurn.id)
            .limit(limit)
            .offset(offset)
        )
    )
    if not rows:
        return []
    ids = [turn.id for turn, _ in rows]
    evidence_by_turn: dict[str, list[CompetencyEvidence]] = {}
    for item in db.scalars(
        select(CompetencyEvidence)
        .where(CompetencyEvidence.turn_id.in_(ids), CompetencyEvidence.criterion_id != "aggregate")
        .order_by(CompetencyEvidence.created_at, CompetencyEvidence.id)
    ):
        evidence_by_turn.setdefault(item.turn_id, []).append(item)
    attempts_by_turn: dict[str, list[RevisionAttempt]] = {}
    for attempt in db.scalars(
        select(RevisionAttempt)
        .where(RevisionAttempt.turn_id.in_(ids), RevisionAttempt.user_id == user.id)
        .order_by(RevisionAttempt.created_at, RevisionAttempt.id)
    ):
        attempts_by_turn.setdefault(attempt.turn_id, []).append(attempt)
    bookmarks = set(
        db.scalars(
            select(RevisionBookmark.turn_id).where(
                RevisionBookmark.turn_id.in_(ids), RevisionBookmark.user_id == user.id
            )
        )
    )
    project_ids = {
        session.selected_project_id
        for _, session in rows
        if session.selected_project_id and not session.encrypted_project_snapshot
    }
    projects = (
        {
            project.id: project
            for project in db.scalars(
                select(ResumeProject)
                .join(ResumeVersion)
                .join(Resume)
                .where(ResumeProject.id.in_(project_ids), Resume.user_id == user.id)
            )
        }
        if project_ids
        else {}
    )
    return [
        revision_payload(
            db,
            turn,
            session,
            evidence=evidence_by_turn.get(turn.id, []) if session.status == "completed" else [],
            attempts=attempts_by_turn.get(turn.id, []),
            bookmarked=turn.id in bookmarks,
            legacy_projects=projects,
        )
        for turn, session in rows
    ]


def bookmark_question(
    db: Session, user: User, turn_id: str, bookmarked: bool
) -> RevisionQuestionResponse:
    turn, session = owned_turn(db, user, turn_id)
    marker = db.get(RevisionBookmark, turn_id)
    if bookmarked and marker is None:
        db.add(RevisionBookmark(turn_id=turn_id, user_id=user.id))
    elif not bookmarked and marker is not None:
        db.delete(marker)
    db.commit()
    return revision_payload(db, turn, session)


def save_attempt(
    db: Session, user: User, turn_id: str, answer: str, key: str
) -> RevisionQuestionResponse:
    turn, session = owned_turn(db, user, turn_id)
    if session.status != "completed":
        raise HTTPException(
            status_code=409, detail="Finish the assessment before revision practice"
        )
    existing = db.scalar(
        select(RevisionAttempt).where(
            RevisionAttempt.turn_id == turn_id, RevisionAttempt.idempotency_key == key
        )
    )
    if existing:
        if decrypt_text(existing.encrypted_answer) != answer:
            raise HTTPException(
                status_code=409, detail="This submission key already saved a different answer"
            )
    else:
        db.add(
            RevisionAttempt(
                turn_id=turn_id,
                user_id=user.id,
                encrypted_answer=encrypt_text(answer),
                idempotency_key=key,
            )
        )
        try:
            db.commit()
        except IntegrityError:
            db.rollback()
            existing = db.scalar(
                select(RevisionAttempt).where(
                    RevisionAttempt.turn_id == turn_id, RevisionAttempt.idempotency_key == key
                )
            )
            if existing is None:
                raise
            if decrypt_text(existing.encrypted_answer) != answer:
                raise HTTPException(
                    status_code=409, detail="This submission key already saved a different answer"
                ) from None
    return revision_payload(db, turn, session)
