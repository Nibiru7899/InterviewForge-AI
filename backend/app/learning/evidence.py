"""Conservative read-only projection of finalized accepted evidence."""

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.infrastructure.models import (
    CompetencyEvidence,
    EvidenceContradiction,
    InterviewTurn,
)
from app.learning.schemas import Knowledge
from app.roles.catalog import RoleDefinition


def project(
    db: Session, session_id: str | None, role: RoleDefinition, facts: dict[str, object]
) -> list[Knowledge]:
    turns = (
        {
            t.id: t
            for t in db.scalars(select(InterviewTurn).where(InterviewTurn.session_id == session_id))
        }
        if session_id
        else {}
    )
    evidence = (
        list(
            db.scalars(
                select(CompetencyEvidence).where(
                    CompetencyEvidence.session_id == session_id,
                    CompetencyEvidence.criterion_id == "aggregate",
                )
            )
        )
        if session_id
        else []
    )
    conflicts = (
        {
            c.competency_id
            for c in db.scalars(
                select(EvidenceContradiction).where(
                    EvidenceContradiction.session_id == session_id,
                    EvidenceContradiction.status != "RESOLVED",
                )
            )
        }
        if session_id
        else set()
    )
    fact_items = facts.get("competencies", [])
    by_id = (
        {str(f["competency_id"]): f for f in fact_items if isinstance(f, dict)}
        if isinstance(fact_items, list)
        else {}
    )
    result = []
    for competency in role.competencies:
        fact = by_id.get(competency.id, {})
        source = str(fact.get("status", "not_assessed"))
        for topic in competency.subtopics:
            topic_turns = [
                t for t in turns.values() if t.assessment_objective.get("subtopic_id") == topic.id
            ]
            ids = {t.id for t in topic_turns}
            supporting = [
                e
                for e in evidence
                if e.turn_id in ids and e.competency_id == competency.id and e.reliability > 0
            ]
            state = "not_assessed"
            limitations = []
            if competency.id in conflicts or source == "unresolved_contradiction":
                state = "contradictory"
                limitations.append(
                    "Conflict is recorded at competency scope; topic cause unresolved."
                )
            elif topic_turns and not supporting:
                state = (
                    "insufficient_evidence"
                    if any(t.follow_up_signals.get("criterion_observations") for t in topic_turns)
                    else "evaluation_unavailable"
                    if any(t.encrypted_answer for t in topic_turns)
                    else "insufficient_evidence"
                )
            elif supporting:
                state = "insufficient_evidence"
                strong = {
                    e.novelty_family
                    for e in supporting
                    if e.reliability >= 0.65 and e.score >= 0.70
                }
                weak = {
                    e.novelty_family
                    for e in supporting
                    if e.reliability >= 0.65 and e.score < competency.target_mastery - 0.10
                }
                if (
                    source in {"strong_evidence", "demonstrated_strength", "meets_target"}
                    and len(strong) >= competency.minimum_independent_evidence
                ):
                    state = "demonstrated"
                elif (
                    source == "improvement_needed"
                    and len(weak) >= competency.minimum_independent_evidence
                ):
                    state = "supported_weakness"
            elif source != "not_assessed":
                limitations.append("Competency evidence cannot be attributed to this topic.")
            if state == "supported_weakness":
                limitations.append(
                    "Remediation inherits accepted assessment semantics; "
                    "no new model-quality validation is implied."
                )
            result.append(
                Knowledge(
                    topic_id=topic.id,
                    state=state,  # type: ignore[arg-type]
                    source_status=source,
                    evidence_ids=sorted(e.id for e in supporting),
                    turn_ids=sorted(ids),
                    limitations=limitations,
                )
            )
    return result
