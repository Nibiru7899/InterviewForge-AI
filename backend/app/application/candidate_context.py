"""Candidate topic mentions are inspectable context, never assessed mastery."""

import re
from hashlib import sha256
from typing import cast

from pydantic import BaseModel, Field, ValidationError
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.agents.contracts import EvaluatorOutput
from app.infrastructure.crypto import decrypt_bound, decrypt_text, encrypt_bound
from app.infrastructure.models import AssessmentSession, CandidateTopicAnchor, InterviewTurn, new_id
from app.roles.catalog import get_role


class TopicProposal(BaseModel):
    topic_id: str
    start_offset: int = Field(ge=0)
    end_offset: int = Field(ge=0)
    quote: str = Field(min_length=3, max_length=1200)


GENERIC = {
    "state",
    "pipeline",
    "bias",
    "validation",
    "monitoring",
    "model",
    "data",
    "python",
    "process",
    "user",
    "service",
    "memory",
    "cpu",
    "limit",
    "build",
    "metric",
}
BOUNDARY = re.compile(r"[.;\n]|\bbut\b", re.I)
NEGATED = re.compile(r"\b(no|not|never|without|haven't|have not|didn't|did not)\b", re.I)
EXPERIENCE = re.compile(
    r"\b(?:I|we)\s+(?:have\s+)?(?:used|built|implemented|trained|deployed|tested)\b", re.I
)
MECHANISM = re.compile(
    r"\b(frozen|freeze|gradient|because|parameters|weights|validate|validated|isolation|transaction|ownership|latency|index|tested|implemented|trained|deployed)\b",
    re.I,
)


def _matches(aliases: tuple[str, ...], text: str) -> list[re.Match[str]]:
    return [
        m
        for alias in aliases
        if alias.casefold() not in GENERIC and len(alias) >= 3
        for m in re.finditer(r"(?<!\w)" + re.escape(alias) + r"(?!\w)", text, re.I)
    ]


def proposed_topics(role_id: str | None, answer: str) -> list[TopicProposal]:
    """Bounded local fallback for known, role-relevant terms; no external inference."""
    role = get_role(role_id) if role_id else None
    result = []
    for competency in role.competencies if role else ():
        for topic in competency.subtopics:
            matches = _matches((topic.name, *topic.aliases), answer)
            if not matches:
                continue
            match = max(matches, key=lambda item: item.start())
            left = max((m.end() for m in BOUNDARY.finditer(answer[: match.start()])), default=0)
            after = BOUNDARY.search(answer, match.end())
            right = after.start() if after else len(answer)
            if right - left <= 1200:
                result.append(
                    TopicProposal(
                        topic_id=topic.id,
                        start_offset=left,
                        end_offset=right,
                        quote=answer[left:right],
                    )
                )
    return result[:8]


def register_topics(
    db: Session,
    session: AssessmentSession,
    turn: InterviewTurn,
    answer: str,
    evaluation: EvaluatorOutput | None,
) -> None:
    if turn.session_id != session.id:
        raise ValueError("Topic context must belong to the submitted session")
    role = get_role(session.role_id) if session.role_id else None
    topics = (
        {
            topic.id: (competency.id, topic)
            for competency in role.competencies
            for topic in competency.subtopics
        }
        if role
        else {}
    )
    proposals = proposed_topics(session.role_id, answer)
    for raw in evaluation.topic_proposals if evaluation else []:
        try:
            proposal = TopicProposal.model_validate(raw)
        except ValidationError:
            continue
        if (
            proposal.topic_id in topics
            and 0 <= proposal.start_offset < proposal.end_offset <= len(answer)
            and answer[proposal.start_offset : proposal.end_offset] == proposal.quote
            and _matches(
                (topics[proposal.topic_id][1].name, *topics[proposal.topic_id][1].aliases),
                proposal.quote,
            )
        ):
            # Prefer full local clauses for polarity. A model cannot hide a preceding 'never'.
            if not any(p.topic_id == proposal.topic_id for p in proposals):
                left = max(
                    (m.end() for m in BOUNDARY.finditer(answer[: proposal.start_offset])), default=0
                )
                after = BOUNDARY.search(answer, proposal.end_offset)
                right = after.start() if after else len(answer)
                if right - left <= 1200:
                    proposals.append(
                        TopicProposal(
                            topic_id=proposal.topic_id,
                            start_offset=left,
                            end_offset=right,
                            quote=answer[left:right],
                        )
                    )
    existing = set(
        db.scalars(
            select(CandidateTopicAnchor.topic_id).where(CandidateTopicAnchor.turn_id == turn.id)
        )
    )
    earlier = set(
        db.scalars(
            select(CandidateTopicAnchor.topic_id).where(
                CandidateTopicAnchor.session_id == session.id
            )
        )
    )
    question = decrypt_text(turn.encrypted_question)
    required = set(cast(list[str], session.job_targeting.get("required_topic_ids", [])))
    preferred = set(cast(list[str], session.job_targeting.get("preferred_topic_ids", [])))
    for proposal in proposals[:8]:
        if proposal.topic_id in existing:
            continue
        competency_id, topic = topics[proposal.topic_id]
        quote = proposal.quote
        matches = _matches((topic.name, *topic.aliases), quote)
        if not matches:
            continue
        match = min(matches, key=lambda item: item.start())
        denied = bool(NEGATED.search(quote[: match.start()])) or bool(
            re.search(r"\b(not used|never used|no experience)\b", quote[match.end() :], re.I)
        )
        experience = bool(EXPERIENCE.search(quote))
        repeated = bool(_matches((topic.name, *topic.aliases), question)) or topic.id in earlier
        stance = (
            "denied"
            if denied
            else "affirmed"
            if repeated and experience
            else "repeated"
            if repeated
            else "introduced"
        )
        substantive = len(quote.split()) >= 8 and bool(MECHANISM.search(quote))
        stuffed = (
            sum(
                p.start_offset == proposal.start_offset and p.end_offset == proposal.end_offset
                for p in proposals
            )
            > 3
        )
        demonstrated = bool(
            evaluation
            and evaluation.reliability >= 0.65
            and competency_id == turn.primary_competency_id
            and topic.id == (turn.assessment_objective or {}).get("subtopic_id")
            and substantive
            and any(
                c.score is not None
                and c.score >= 0.65
                and c.start_offset < proposal.end_offset
                and c.end_offset > proposal.start_offset
                for c in evaluation.criteria
            )
        )
        anchor_id = new_id()
        db.add(
            CandidateTopicAnchor(
                id=anchor_id,
                session_id=session.id,
                turn_id=turn.id,
                answer_version=sha256(answer.encode()).hexdigest(),
                topic_id=topic.id,
                competency_id=competency_id,
                start_offset=proposal.start_offset,
                end_offset=proposal.end_offset,
                encrypted_quote=encrypt_bound(
                    quote, f"anchor:{session.user_id}:{session.id}:{turn.id}:{anchor_id}"
                ),
                stance=stance,
                evidence_kind="demonstrated_knowledge"
                if demonstrated and not denied
                else "experience_claim"
                if experience
                else "knowledge_claim",
                relevance="job" if topic.id in required | preferred else "role",
                probe_eligible=not denied
                and not stuffed
                and substantive
                and (stance == "introduced" or stance == "affirmed" and demonstrated),
                version="anchors.v1",
            )
        )


def anchor_payload(db: Session, session: AssessmentSession) -> list[dict[str, object]]:
    result = []
    rows = db.execute(
        select(CandidateTopicAnchor, InterviewTurn)
        .join(InterviewTurn, CandidateTopicAnchor.turn_id == InterviewTurn.id)
        .where(
            CandidateTopicAnchor.session_id == session.id, InterviewTurn.session_id == session.id
        )
        .order_by(InterviewTurn.sequence, CandidateTopicAnchor.topic_id)
    ).all()
    for anchor, turn in rows:
        answer = decrypt_text(turn.encrypted_answer) if turn.encrypted_answer else ""
        quote = decrypt_bound(
            anchor.encrypted_quote, f"anchor:{session.user_id}:{session.id}:{turn.id}:{anchor.id}"
        )
        valid = (
            anchor.answer_version == sha256(answer.encode()).hexdigest()
            and 0 <= anchor.start_offset < anchor.end_offset <= len(answer)
            and answer[anchor.start_offset : anchor.end_offset] == quote
        )
        result.append(
            {
                "id": anchor.id,
                "turn_id": turn.id,
                "sequence": turn.sequence,
                "answer_version": anchor.answer_version,
                "topic_id": anchor.topic_id,
                "competency_id": anchor.competency_id,
                "start_offset": anchor.start_offset,
                "end_offset": anchor.end_offset,
                "quote": quote,
                "stance": anchor.stance,
                "evidence_kind": anchor.evidence_kind,
                "relevance": anchor.relevance,
                "probe_eligible": anchor.probe_eligible and valid,
                "source_valid": valid,
                "version": anchor.version,
            }
        )
    return result
