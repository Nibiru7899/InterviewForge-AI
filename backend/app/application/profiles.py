"""One grounded, encrypted Profile result per immutable confirmed resume version."""

import time
from datetime import UTC, datetime

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.agents.accounting import call_metadata
from app.agents.contracts import CandidateProfileOutput, ProfileFact
from app.agents.deepseek import AgentRole, configured_model
from app.agents.grounding import positive_technology, supported_excerpt
from app.agents.provider import get_agent_adapter, owned_adapter
from app.agents.services import profile_resume
from app.application.consent import hosted_allowed
from app.infrastructure.crypto import decrypt_text, encrypt_text
from app.infrastructure.models import (
    AgentCall,
    ResumeProfileCache,
    ResumeSpan,
    ResumeVersion,
    User,
)


def confirmed_profile(
    db: Session,
    user: User,
    version: ResumeVersion,
    *,
    refresh: bool = False,
    operation_id: str | None = None,
) -> tuple[CandidateProfileOutput, str]:
    started = time.perf_counter()
    cached = db.get(ResumeProfileCache, version.id)
    model_id = configured_model(AgentRole.PROFILE) if hosted_allowed(db, user.id) else ""
    created = (
        cached.created_at.replace(tzinfo=UTC)
        if cached and cached.created_at.tzinfo is None
        else cached.created_at
        if cached
        else None
    )
    fresh_failure = bool(created and (datetime.now(UTC) - created).total_seconds() < 60)
    if (
        cached
        and not refresh
        and cached.contract_version == "profile-v4-grounded"
        and cached.model_id == model_id
        and (cached.source == "model" or not model_id or fresh_failure)
    ):
        if model_id:
            db.add(
                AgentCall(
                    operation_id=operation_id,
                    resume_version_id=version.id,
                    agent_role="profile",
                    model_id=cached.model_id,
                    outcome="cache_hit",
                    failure_code=None,
                    latency_ms=int((time.perf_counter() - started) * 1000),
                    request_count=0,
                    schema_valid=True,
                    application_accepted=cached.source == "model",
                    fallback_used=cached.source != "model",
                )
            )
        return CandidateProfileOutput.model_validate_json(
            decrypt_text(cached.encrypted_payload)
        ), cached.source
    text = decrypt_text(version.encrypted_redacted_text)
    spans = list(db.scalars(select(ResumeSpan).where(ResumeSpan.resume_version_id == version.id)))
    sources = {span.id: text[span.start_offset : span.end_offset] for span in spans}
    profile = CandidateProfileOutput(
        facts=[
            ProfileFact(kind="resume_claim", text=claim, span_ids=[span_id])
            for span_id, claim in sources.items()
            if claim.strip()
        ]
    )
    source = "deterministic"
    if hosted_allowed(db, user.id):
        result = profile_resume(
            owned_adapter(
                get_agent_adapter(), user.id, f"profile:{version.id}:{operation_id or 'direct'}"
            ),
            text,
            [
                {"id": span.id, "start_offset": span.start_offset, "end_offset": span.end_offset}
                for span in spans
            ],
        )
        call = AgentCall(
            operation_id=operation_id,
            resume_version_id=version.id,
            agent_role="profile",
            model_id=result.model_id,
            **call_metadata(result),
            returned_model_id=result.returned_model_id,
            outcome=result.outcome,
            failure_code=result.failure_code,
            latency_ms=result.latency_ms,
            request_count=result.request_count,
            prompt_tokens=result.prompt_tokens,
            completion_tokens=result.completion_tokens,
            http_status=result.http_status,
            schema_valid=isinstance(result.payload, CandidateProfileOutput),
        )
        db.add(call)
        if isinstance(result.payload, CandidateProfileOutput):
            accepted = grounded_profile(result.payload, sources)
            facts, projects = accepted.facts, accepted.projects
            if facts or projects:
                profile = CandidateProfileOutput(facts=facts, projects=projects)
                source = "model"
        call.application_accepted = source == "model"
        call.fallback_used = source != "model"
    if cached is None:
        cached = ResumeProfileCache(resume_version_id=version.id)
        db.add(cached)
    cached.encrypted_payload = encrypt_text(profile.model_dump_json())
    cached.source, cached.model_id, cached.contract_version = (
        source,
        model_id,
        "profile-v4-grounded",
    )
    cached.created_at = datetime.now(UTC)
    db.flush()
    return profile, source


def grounded_profile(
    output: CandidateProfileOutput, sources: dict[str, str]
) -> CandidateProfileOutput:
    """Production acceptance filter shared by runtime and offline regression evaluation."""

    def grounded(value: str, ids: list[str]) -> bool:
        if not ids or any(item not in sources for item in ids):
            return False
        return supported_excerpt(value, [sources[item] for item in ids])

    facts = [fact for fact in output.facts if grounded(fact.text, fact.span_ids)]
    projects = [
        project
        for project in output.projects
        if all(
            grounded(value, project.span_ids)
            for value in [
                project.name,
                project.description,
                project.contribution,
                project.architecture,
                *project.outcomes,
                *project.metrics,
            ]
        )
        and all(
            positive_technology(value, [sources[item] for item in project.span_ids])
            for value in project.technologies
        )
    ]
    return CandidateProfileOutput(facts=facts, projects=projects)
