"""Owner-requested completed-session study export; blank ratings are not quality results."""

from statistics import quantiles

from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.application.report_audit import question_audit
from app.infrastructure.crypto import decrypt_text
from app.infrastructure.models import (
    AgentCall,
    AssessmentSession,
    CompetencyEvidence,
    InterviewOperation,
    InterviewTurn,
    User,
)


def study_export(db: Session, user: User, session_id: str) -> dict[str, object]:
    session = db.get(AssessmentSession, session_id)
    if session is None or session.user_id != user.id:
        raise HTTPException(status_code=404, detail="Session not found")
    if session.status != "completed":
        raise HTTPException(status_code=409, detail="Study export is available after completion")
    calls = list(db.scalars(select(AgentCall).where(AgentCall.session_id == session.id)))
    evidence = list(
        db.scalars(
            select(CompetencyEvidence).where(
                CompetencyEvidence.session_id == session.id,
                CompetencyEvidence.criterion_id != "aggregate",
            )
        )
    )
    latencies = sorted(
        item.latency_ms for item in calls if item.latency_ms is not None and item.request_count
    )
    tokens_known = (
        bool(calls)
        and all(
            item.prompt_tokens is not None and item.completion_tokens is not None
            for item in calls
            if item.request_count
        )
        and any(item.request_count for item in calls)
    )
    return {
        "scope": "One candidate-owned completed session; not a human-reviewed quality study.",
        "metric_scope": (
            "Session calls only; resume-stage Profile calls are listed separately "
            "and may be reused across sessions."
        ),
        "session_id": session.id,
        "policy": session.policy,
        "mode": session.mode,
        "active_seconds": session.active_seconds,
        "metrics": {
            "transport_success_calls": sum(
                item.http_status is not None and 200 <= item.http_status < 300 for item in calls
            ),
            "schema_valid_calls": sum(item.schema_valid is True for item in calls),
            "application_accepted_calls": sum(item.application_accepted is True for item in calls),
            "fallback_used_calls": sum(item.fallback_used is True for item in calls),
            "acceptance_metadata_known_calls": sum(
                item.application_accepted is not None for item in calls
            ),
            "model_requests": sum(item.request_count for item in calls),
            "prompt_tokens": sum(item.prompt_tokens or 0 for item in calls)
            if tokens_known
            else None,
            "completion_tokens": sum(item.completion_tokens or 0 for item in calls)
            if tokens_known
            else None,
            "p50_model_latency_ms": quantiles(latencies, n=100, method="inclusive")[49]
            if len(latencies) > 1
            else latencies[0]
            if latencies
            else None,
            "p95_model_latency_ms": quantiles(latencies, n=100, method="inclusive")[94]
            if len(latencies) > 1
            else latencies[0]
            if latencies
            else None,
            "fallback_rate": sum(item.fallback_used is True for item in calls)
            / sum(item.fallback_used is not None for item in calls)
            if any(item.fallback_used is not None for item in calls)
            else None,
            "transport_fallback_rate": sum(item.outcome == "fallback" for item in calls)
            / len(calls)
            if calls
            else None,
            "known_prompt_tokens": sum(item.prompt_tokens or 0 for item in calls),
            "known_completion_tokens": sum(item.completion_tokens or 0 for item in calls),
            "token_usage_known_calls": sum(item.prompt_tokens is not None for item in calls),
            "asr_latency_ms": None,
            "asr_limitation": "ASR timings are browser-only, not stored with candidate content.",
        },
        "calls": [
            {
                "agent": item.agent_role,
                "configured_model": item.model_id,
                "returned_model": item.returned_model_id,
                "outcome": item.outcome,
                "failure_code": item.failure_code,
                "latency_ms": item.latency_ms,
                "requests": item.request_count,
                "prompt_tokens": item.prompt_tokens,
                "completion_tokens": item.completion_tokens,
                "http_status": item.http_status,
                "schema_valid": item.schema_valid,
                "application_accepted": item.application_accepted,
                "fallback_used": item.fallback_used,
            }
            for item in calls
        ],
        "resume_stage_calls": [
            {
                "agent": item.agent_role,
                "configured_model": item.model_id,
                "returned_model": item.returned_model_id,
                "outcome": item.outcome,
                "failure_code": item.failure_code,
                "latency_ms": item.latency_ms,
                "requests": item.request_count,
                "prompt_tokens": item.prompt_tokens,
                "completion_tokens": item.completion_tokens,
                "http_status": item.http_status,
                "schema_valid": item.schema_valid,
                "application_accepted": item.application_accepted,
                "fallback_used": item.fallback_used,
            }
            for item in db.scalars(
                select(AgentCall).where(AgentCall.resume_version_id == session.resume_version_id)
            )
        ],
        "operations": [
            {
                "kind": item.kind,
                "elapsed_ms": item.latency_ms,
                "execution_ms": item.execution_ms,
                "status": item.status,
            }
            for item in db.scalars(
                select(InterviewOperation).where(InterviewOperation.session_id == session.id)
            )
        ],
        "selection_audit": question_audit(db, session),
        "review_rows": [
            {
                "turn_id": turn.id,
                "question": decrypt_text(turn.encrypted_question),
                "answer": decrypt_text(turn.encrypted_answer) if turn.encrypted_answer else None,
                "objective": turn.assessment_objective,
                "generation_source": turn.question_source,
                "evaluation_status": turn.status,
                "rubric_snapshot": turn.rubric_snapshot,
                "validated_evidence": [
                    {
                        "criterion_id": item.criterion_id,
                        "score": item.score,
                        "reliability": item.reliability,
                        "quote": decrypt_text(item.encrypted_quote),
                        "start_offset": item.start_offset,
                        "end_offset": item.end_offset,
                    }
                    for item in evidence
                    if item.turn_id == turn.id
                ],
                "ratings": dict.fromkeys(
                    (
                        "relevance",
                        "difficulty_appropriateness",
                        "resume_grounding",
                        "role_grounding",
                        "clarity",
                        "redundancy",
                        "technical_correctness",
                    )
                ),
                "reviewer_notes": None,
            }
            for turn in db.scalars(
                select(InterviewTurn)
                .where(InterviewTurn.session_id == session.id)
                .order_by(InterviewTurn.sequence)
            )
        ],
        "review_method": (
            "Human ratings are blank. Collect consent, anonymize, then use a documented "
            "1–5 rating protocol."
        ),
    }
