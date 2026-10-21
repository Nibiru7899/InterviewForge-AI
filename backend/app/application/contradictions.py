"""Persist conflicts; only an explicit, grounded diagnostic can resolve them."""

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.agents.contracts import EvaluatorOutput
from app.infrastructure.crypto import decrypt_text, encrypt_text
from app.infrastructure.models import (
    CompetencyEvidence,
    EvidenceContradiction,
    InterviewTurn,
    SessionCompetencyState,
    now,
)


def open_conflicts(db: Session, session_id: str, competency_id: str) -> list[EvidenceContradiction]:
    result = list(
        db.scalars(
            select(EvidenceContradiction).where(
                EvidenceContradiction.session_id == session_id,
                EvidenceContradiction.competency_id == competency_id,
                EvidenceContradiction.status != "RESOLVED",
            )
        )
    )
    from app.application.learning_context import prior_conflicts
    from app.infrastructure.models import AssessmentSession

    session = db.get(AssessmentSession, session_id)
    if session and session.learning_purpose:
        result += prior_conflicts(db, session, competency_id)
    return result


def conflict_context(db: Session, conflicts: list[EvidenceContradiction]) -> list[dict[str, str]]:
    return [
        {
            "conflict_id": row.id,
            "earlier_claim": decrypt_text(a.encrypted_quote),
            "later_claim": decrypt_text(b.encrypted_quote),
        }
        for row in conflicts
        if (a := db.get(CompetencyEvidence, row.evidence_a_id)) is not None
        and (b := db.get(CompetencyEvidence, row.evidence_b_id)) is not None
    ]


def reconcile_evidence(
    db: Session, turn: InterviewTurn, evaluation: EvaluatorOutput, answer: str
) -> None:
    db.flush()
    rows = list(
        db.scalars(
            select(CompetencyEvidence)
            .where(
                CompetencyEvidence.session_id == turn.session_id,
                CompetencyEvidence.competency_id == turn.primary_competency_id,
                CompetencyEvidence.criterion_id == "aggregate",
            )
            .order_by(CompetencyEvidence.created_at)
        )
    )
    current = next((row for row in rows if row.turn_id == turn.id), None)
    if current is None:
        return
    conflicts = open_conflicts(db, turn.session_id, turn.primary_competency_id)
    if turn.question_intent == "resolve_contradiction":
        for conflict in conflicts:
            resolution = next(
                (
                    item
                    for item in evaluation.conflict_resolutions
                    if item.conflict_id == conflict.id
                ),
                None,
            )
            if (
                resolution
                and resolution.reconciled
                and len(resolution.quote.strip()) >= 25
                and answer[resolution.start_offset : resolution.end_offset] == resolution.quote
                and current.score >= 0.70
                and current.reliability >= 0.65
            ):
                if conflict.session_id == turn.session_id:
                    conflict.status = "RESOLVED"
                    conflict.resolution_evidence_id = current.id
                    conflict.resolved_at = now()
                else:
                    from app.application.learning_context import record_resolution
                    from app.infrastructure.models import AssessmentSession

                    session = db.get(AssessmentSession, turn.session_id)
                    assert session is not None
                    record_resolution(db, session, conflict, current.id)
            else:
                if conflict.session_id == turn.session_id:
                    conflict.status = "UNRESOLVED"
    elif evaluation.contradiction_signals:
        reference = next(
            (item for item in evaluation.diagnostics if item.get("kind") == "contradiction"), None
        )
        earlier = (
            db.get(CompetencyEvidence, reference["earlier_evidence_id"]) if reference else None
        )
        later = (
            db.scalar(
                select(CompetencyEvidence).where(
                    CompetencyEvidence.turn_id == turn.id,
                    CompetencyEvidence.criterion_id == reference["criterion_id"],
                )
            )
            if reference
            else None
        )
        if (
            earlier is not None
            and later is not None
            and earlier.session_id in _eligible_sessions(db, turn)
            and earlier.competency_id == turn.primary_competency_id
            and earlier.criterion_id == later.criterion_id
            and earlier.turn_id != turn.id
        ):
            db.add(
                EvidenceContradiction(
                    session_id=turn.session_id,
                    competency_id=turn.primary_competency_id,
                    evidence_a_id=earlier.id,
                    evidence_b_id=later.id,
                    status="OPEN",
                    encrypted_conflict_summary=encrypt_text(
                        f"Evidence conflict for criterion {later.criterion_id}."
                    ),
                )
            )
    db.flush()
    state = db.scalar(
        select(SessionCompetencyState).where(
            SessionCompetencyState.session_id == turn.session_id,
            SessionCompetencyState.competency_id == turn.primary_competency_id,
        )
    )
    if state is not None:
        # New records are semantic conflicts. Preserve old numeric-only counts
        # for historical sessions rather than silently declaring them resolved.
        has_history = db.scalar(
            select(EvidenceContradiction.id).where(
                EvidenceContradiction.session_id == turn.session_id,
                EvidenceContradiction.competency_id == turn.primary_competency_id,
            )
        )
        if has_history or conflicts:
            state.contradiction_count = len(
                open_conflicts(db, turn.session_id, turn.primary_competency_id)
            )
        state.completed = (
            state.independent_evidence_count >= 2
            and state.uncertainty <= 0.25
            and not state.contradiction_count
        )


def _eligible_sessions(db: Session, turn: InterviewTurn) -> list[str]:
    from app.application.learning_context import source_sessions
    from app.infrastructure.models import AssessmentSession

    session = db.get(AssessmentSession, turn.session_id)
    assert session is not None
    return source_sessions(db, session)
