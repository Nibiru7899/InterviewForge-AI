"""Completed-only explanations from stored decisions and validated interview evidence."""

import json
import re

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.application.candidate_context import anchor_payload
from app.application.job_targeting import map_job_description
from app.infrastructure.crypto import decrypt_bound, decrypt_text
from app.infrastructure.models import (
    AssessmentSession,
    CompetencyEvidence,
    InterviewTurn,
    PlannerAction,
    QuestionSelectionDecision,
    ResumeVersion,
)
from app.roles.catalog import RoleDefinition, get_role
from app.roles.topics import topics_for


def reviewed_targeting(
    session: AssessmentSession, role: RoleDefinition | None
) -> dict[str, object]:
    if not session.encrypted_job_description or not role:
        return {}
    frozen = session.job_targeting.get("encrypted_review")
    if isinstance(frozen, str):
        payload: dict[str, object] = json.loads(
            decrypt_bound(frozen, f"target:{session.user_id}:{session.id}")
        )
        return {
            **payload,
            "confirmation": session.job_targeting.get("confirmation"),
            "snapshot_id": session.id,
        }
    return map_job_description(decrypt_text(session.encrypted_job_description), role)


def question_audit(db: Session, session: AssessmentSession) -> list[dict[str, object]]:
    anchors = anchor_payload(db, session)
    actions = {
        item.after_turn_id: item.reason_codes
        for item in db.scalars(select(PlannerAction).where(PlannerAction.session_id == session.id))
    }
    decisions = {
        item.turn_sequence: item
        for item in db.scalars(
            select(QuestionSelectionDecision).where(
                QuestionSelectionDecision.session_id == session.id
            )
        )
    }
    return [
        {
            "turn_id": turn.id,
            "sequence": turn.sequence,
            "question": decrypt_text(turn.encrypted_question),
            "objective": turn.assessment_objective or {},
            "candidate_context": [a for a in anchors if a["turn_id"] == turn.id],
            "intent": turn.question_intent,
            "factors": decisions[turn.sequence].breakdown if turn.sequence in decisions else {},
            "reason_codes": actions.get(turn.parent_turn_id or "", [])
            or ([turn.question_intent] if turn.question_intent else []),
            "exclusion_count": len(decisions[turn.sequence].exclusions)
            if turn.sequence in decisions
            else 0,
            "limitation": "Saved factors only; historical missing factors are not reconstructed.",
        }
        for turn in db.scalars(
            select(InterviewTurn)
            .where(InterviewTurn.session_id == session.id)
            .order_by(InterviewTurn.sequence)
        )
    ]


def resume_claims(
    db: Session, session: AssessmentSession, competencies: list[dict[str, object]]
) -> list[dict[str, object]]:
    role = get_role(session.role_id) if session.role_id else None
    version = (
        db.get(ResumeVersion, session.resume_version_id) if session.resume_version_id else None
    )
    if version is None:
        return []
    if role is None:
        from app.application.project_context import session_project

        facts = session_project(db, session)
        if not facts:
            return []
        claims: list[dict[str, object]] = []
        for field, dimension in (
            ("contribution", "project.ownership"),
            ("architecture", "project.architecture"),
            ("outcomes", "project.validation"),
        ):
            value = facts.get(field)
            if not value:
                continue
            fact = next((item for item in competencies if item["competency_id"] == dimension), None)
            status = "INSUFFICIENT_EVIDENCE"
            if fact and fact["status"] in {
                "strong_evidence",
                "demonstrated_strength",
                "meets_target",
            }:
                status = "DEMONSTRATED"
            elif (
                fact
                and fact["evidence_count"]
                and isinstance(fact["observed_score"], (float, int))
                and fact["observed_score"] >= 0.7
            ):
                status = "PARTIALLY_DEMONSTRATED"
            claims.append(
                {
                    "claim": field.title(),
                    "status": status,
                    "evidence": fact["evidence_summary"] if fact else [],
                    "scope": "Evidence supports this dimension, not all details of the claim.",
                }
            )
        # Dimension-level answers do not establish individual technology mastery.
        technologies = facts.get("technologies", [])
        if isinstance(technologies, list):
            claims.extend(
                {
                    "claim": str(technology),
                    "status": "INSUFFICIENT_EVIDENCE",
                    "evidence": [],
                    "scope": "Project dimensions do not independently verify technology mastery.",
                }
                for technology in technologies
            )
        return claims
    text = decrypt_text(version.encrypted_redacted_text)
    turns = {
        item.id: item
        for item in db.scalars(select(InterviewTurn).where(InterviewTurn.session_id == session.id))
    }
    evidence = list(
        db.scalars(
            select(CompetencyEvidence).where(
                CompetencyEvidence.session_id == session.id,
                CompetencyEvidence.criterion_id == "aggregate",
            )
        )
    )
    claims = []
    for competency in role.competencies:
        for topic in topics_for(competency.id):
            mentions = [
                alias
                for alias in topic.aliases
                if re.search(rf"(?<!\w){re.escape(alias)}(?!\w)", text, re.I)
            ]
            if not mentions:
                continue
            supporting = [
                item
                for item in evidence
                if item.turn_id in turns
                and turns[item.turn_id].assessment_objective.get("subtopic_id") == topic.id
                and item.score >= 0.70
                and item.reliability >= 0.65
            ]
            families = {item.novelty_family for item in supporting}
            fact = next(item for item in competencies if item["competency_id"] == competency.id)
            status = "INSUFFICIENT_EVIDENCE"
            if supporting:
                status = "PARTIALLY_DEMONSTRATED"
            if len(families) >= 2 and fact["status"] in {
                "strong_evidence",
                "demonstrated_strength",
                "meets_target",
            }:
                status = "DEMONSTRATED"
            claims.append(
                {
                    "claim": topic.name,
                    "resume_mentions": mentions,
                    "status": status,
                    "evidence": [decrypt_text(item.encrypted_quote) for item in supporting][:2],
                    "scope": "Verification covers this subtopic, not all uses of the technology.",
                }
            )
    return claims
