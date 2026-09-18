import json
from datetime import UTC, datetime
from difflib import SequenceMatcher
from hashlib import sha256
from typing import Literal

from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.agents.contracts import (
    CandidateProfileOutput,
    CriterionEvaluation,
    DynamicQuestionRequest,
    EvaluatorOutput,
    InterviewBlueprintOutput,
    InterviewerOutput,
    PlannerActionOutput,
)
from app.agents.openrouter import AgentRole, InvocationResult
from app.agents.provider import get_agent_adapter
from app.agents.services import (
    evaluate_answer,
    generate_question,
    phrase_question,
    plan_interview,
    plan_next_action,
    profile_resume,
)
from app.assessment.policies import InterviewPolicy
from app.assessment.project_dimensions import (
    PROJECT_DIMENSIONS,
    PROJECT_QUESTIONS,
    get_project_dimension,
)
from app.assessment.questions import QuestionDefinition, get_questions
from app.assessment.ranker import select_question, stopping_reason
from app.assessment.skill_state import SkillState
from app.infrastructure.crypto import decrypt_text, encrypt_text
from app.infrastructure.models import (
    AgentCall,
    AssessmentSession,
    CandidateProfile,
    ClarificationEvent,
    CompetencyEvidence,
    Consent,
    InterviewBlueprint,
    InterviewTurn,
    PlannerAction,
    QuestionSelectionDecision,
    ResumeProject,
    ResumeSpan,
    ResumeVersion,
    SessionCompetencyState,
    User,
    now,
)
from app.orchestration.workflow import trace_workflow
from app.resumes.projects import project_payload
from app.roles.catalog import get_role


def _owned_session(db: Session, user: User, session_id: str) -> AssessmentSession:
    session = db.get(AssessmentSession, session_id)
    if session is None or session.user_id != user.id:
        raise HTTPException(status_code=404, detail="Session not found")
    return session


def _record_agent_call(
    db: Session, session: AssessmentSession, role: AgentRole, result: InvocationResult
) -> None:
    db.add(
        AgentCall(
            session_id=session.id,
            agent_role=role.value,
            model_id=result.model_id,
            outcome=result.outcome,
            failure_code=result.failure_code,
            latency_ms=result.latency_ms,
        )
    )


def _span_payload(db: Session, version: ResumeVersion, text: str) -> list[dict[str, object]]:
    spans = list(db.scalars(select(ResumeSpan).where(ResumeSpan.resume_version_id == version.id)))
    if not spans:
        cursor = 0
        for index, line in enumerate(text.splitlines()):
            if not line:
                cursor += 1
                continue
            start = text.find(line, cursor)
            spans.append(
                ResumeSpan(
                    id=f"{version.id}:line:{index}",
                    resume_version_id=version.id,
                    start_offset=start,
                    end_offset=start + len(line),
                )
            )
            cursor = start + len(line)
        db.add_all(spans)
    return [
        {"id": span.id, "start_offset": span.start_offset, "end_offset": span.end_offset}
        for span in spans
    ]


def _fallback_profile(spans: list[dict[str, object]]) -> CandidateProfileOutput:
    del spans
    return CandidateProfileOutput(facts=[])


def _fallback_blueprint(competency_ids: list[str]) -> InterviewBlueprintOutput:
    return InterviewBlueprintOutput(competency_ids=competency_ids)


def _hosted_consent(db: Session, user: User) -> bool:
    consent = db.scalar(select(Consent).where(Consent.user_id == user.id))
    return bool(consent and consent.hosted_processing)


def _validate_profile(
    profile: CandidateProfileOutput, allowed_span_ids: set[str]
) -> CandidateProfileOutput | None:
    for fact in profile.facts:
        if any(span_id not in allowed_span_ids for span_id in fact.span_ids):
            return None
    for project in profile.projects:
        if any(span_id not in allowed_span_ids for span_id in project.span_ids):
            return None
    return profile


def _validate_blueprint(
    blueprint: InterviewBlueprintOutput, competency_ids: set[str]
) -> InterviewBlueprintOutput | None:
    if not blueprint.competency_ids or any(
        item not in competency_ids for item in blueprint.competency_ids
    ):
        return None
    return blueprint


def _live_payload(db: Session, session: AssessmentSession) -> dict[str, object]:
    role = get_role(session.role_id) if session.role_id else None
    if role is None and session.mode != "project_deep_dive":
        raise HTTPException(status_code=409, detail="Role catalog version is unavailable")
    project_name = _project_name(db, session)
    turn = db.scalar(
        select(InterviewTurn)
        .where(InterviewTurn.session_id == session.id, InterviewTurn.status == "asked")
        .order_by(InterviewTurn.sequence.desc())
    )
    elapsed = _active_elapsed(session)
    asked_count = len(
        list(db.scalars(select(InterviewTurn.id).where(InterviewTurn.session_id == session.id)))
    )
    payload: dict[str, object] = {
        "session_id": session.id,
        "role_name": role.name if role else None,
        "display_title": project_name or (role.name if role else "Project Deep Dive"),
        "status": session.status,
        "question_number": turn.sequence if turn else asked_count,
        "question_budget": session.question_budget,
        "elapsed_seconds": max(elapsed, 0),
        "time_budget_seconds": session.time_budget_seconds,
        "can_resume": session.status == "paused",
        "stopping_reason": session.stopping_reason,
        "mode": session.mode,
        "project_name": project_name,
        "generation_state": "idle",
        "turn": None,
    }
    if turn:
        payload["turn"] = {
            "id": turn.id,
            "sequence": turn.sequence,
            "category": turn.primary_competency_id.replace("_", " ").title(),
            "question": decrypt_text(turn.encrypted_question),
        }
        payload["generation_state"] = (
            "standard_fallback" if turn.question_source != "dynamic" else "dynamic"
        )
    return payload


def _aware(value: datetime | None) -> datetime | None:
    return value.replace(tzinfo=UTC) if value and value.tzinfo is None else value


def _active_elapsed(session: AssessmentSession) -> int:
    elapsed = session.active_seconds or 0
    active_started_at = _aware(session.active_started_at)
    if session.status == "active" and active_started_at:
        elapsed += max(0, int((now() - active_started_at).total_seconds()))
    return elapsed


def _stop_active_clock(session: AssessmentSession) -> None:
    session.active_seconds = _active_elapsed(session)
    session.active_started_at = None


def _profile_relevance(db: Session, session: AssessmentSession) -> set[str]:
    stored = db.scalar(select(CandidateProfile).where(CandidateProfile.session_id == session.id))
    text = ""
    if stored is not None:
        profile = CandidateProfileOutput.model_validate_json(decrypt_text(stored.encrypted_payload))
        text = " ".join(fact.text.lower() for fact in profile.facts)
    project = _project_context(db, session)
    if project:
        text += " " + " ".join(str(value).lower() for value in project.values())
    role = get_role(session.role_id) if session.role_id else None
    if role is None:
        return set()
    return {
        item.id
        for item in role.competencies
        if any(
            token in text for token in item.name.lower().replace("/", " ").split() if len(token) > 3
        )
    }


def _questions_for_session(session: AssessmentSession) -> tuple[QuestionDefinition, ...]:
    if session.mode == "project_deep_dive" and session.role_id is None:
        return PROJECT_QUESTIONS
    return get_questions(session.role_id or "")


def _definition_for_session(session: AssessmentSession, competency_id: str) -> str:
    if session.mode == "project_deep_dive" and session.role_id is None:
        dimension = get_project_dimension(competency_id)
        return dimension.definition if dimension else "Confirmed project understanding."
    role = get_role(session.role_id) if session.role_id else None
    return (
        next(
            (item.definition for item in role.competencies if item.id == competency_id),
            "Interview competency.",
        )
        if role
        else "Interview competency."
    )


def _project_context(db: Session, session: AssessmentSession) -> dict[str, object] | None:
    if not session.selected_project_id:
        return None
    project = db.get(ResumeProject, session.selected_project_id)
    if project is None or not project.is_confirmed:
        return None
    payload = project_payload(project)
    payload.pop("id", None)
    payload.pop("is_confirmed", None)
    return payload


def _project_name(db: Session, session: AssessmentSession) -> str | None:
    project = _project_context(db, session)
    return str(project["name"]) if project and project.get("name") else None


def _question_validation(
    wording: str,
    previous_questions: list[str],
    project: dict[str, object] | None,
) -> tuple[bool, list[str]]:
    failures: list[str] = []
    normalized = " ".join(wording.split())
    if not 20 <= len(normalized) <= 600 or normalized.count("?") != 1:
        failures.append("not_one_bounded_question")
    lowered = normalized.lower()
    if any(word in lowered for word in ("rubric", "mastery", "uncertainty", "score you")):
        failures.append("reveals_assessment_internals")
    if any(
        SequenceMatcher(None, lowered, old.lower()).ratio() >= 0.82 for old in previous_questions
    ):
        failures.append("repeats_previous_question")
    if project:
        grounding = " ".join(
            str(value)
            for key, value in project.items()
            if key in {"name", "description", "technologies", "contribution", "architecture"}
        ).lower()
        terms = {term.strip(".,:;()[]") for term in grounding.split() if len(term) >= 4}
        if terms and not any(term in lowered for term in terms):
            failures.append("unsupported_project_grounding")
    return not failures, failures


def _normalize_generated_question(wording: str) -> str:
    normalized = " ".join(wording.replace("\ufffd", "—").split()).strip(' `*_"')
    for prefix in ("Question:", "Interview question:"):
        if normalized.casefold().startswith(prefix.casefold()):
            normalized = normalized[len(prefix) :].strip()
            break
    return normalized


def _fallback_question(
    question: QuestionDefinition,
    intent: str,
    project: dict[str, object] | None,
    previous_questions: list[str],
    previous_answer: str,
) -> tuple[str, int]:
    if not project:
        return question.template.format(project="this interview"), 0
    name = str(project.get("name") or "this project")
    technology_values = project.get("technologies", [])
    technologies = (
        [str(item) for item in technology_values if str(item).strip()]
        if isinstance(technology_values, list)
        else []
    )
    technology = (
        technologies[len(previous_questions) % len(technologies)]
        if technologies
        else "the core system"
    )
    dimension = question.primary_competency_id.removeprefix("project.")
    follow_up = bool(previous_answer.strip())
    variants: dict[str, list[str]] = {
        "ownership": [
            f"In {name}, which part of {technology} did you personally implement, "
            "and what concrete change did you make?",
            f"For {name}, where did your responsibility end and another contributor's "
            f"begin when working on {technology}?",
            f"What is one {name} implementation decision you personally owned, and how "
            "can you distinguish your work from the team's work?",
        ],
        "architecture": [
            f"Walk through one request or data flow in {name}, including where {technology} "
            "fits and why that boundary exists?",
            f"If traffic or data volume in {name} increased tenfold, which architectural "
            f"boundary around {technology} would fail first and why?",
            f"Which interface between two components of {name} was hardest to design, "
            "and what contract did you enforce there?",
        ],
        "technical-depth": [
            f"What happens internally in {technology} during the most important execution "
            f"path in {name}?",
            f"Describe a low-level limitation of {technology} that affected how you "
            f"implemented {name}?",
            f"Which assumption about {technology} did you verify experimentally while "
            f"building {name}, and what did you observe?",
        ],
        "decisions": [
            f"What alternative to {technology} did you consider for {name}, and what "
            "evidence drove your final choice?",
            f"Describe a trade-off in {name} where improving one quality made another "
            "worse, and how you chose the balance?",
            f"Which design decision in {name} would you reverse today, and what new "
            "evidence changed your view?",
        ],
        "debugging": [
            f"Describe a real failure in {name} involving {technology}: what signal narrowed "
            "the cause and what was the fix?",
            f"If {technology} started returning inconsistent results in {name}, what would "
            "you inspect first and how would each check reduce the search space?",
            f"What was the hardest defect in {name} to reproduce, and which observation "
            "finally separated the root cause from a symptom?",
        ],
        "validation": [
            f"How did you verify that {name} worked beyond a successful demo, and what "
            "result did you measure?",
            f"Which claim about {name}'s outcome is still unverified, and what experiment "
            "would establish it?",
            f"What test or metric for {technology} in {name} caught a problem that manual "
            "checking missed?",
        ],
    }
    candidates = variants.get(dimension, [question.template.format(project=name)])
    verification_follow_up = follow_up and intent in {
        "verify_gap",
        "verify_claim",
        "resolve_contradiction",
    }
    if verification_follow_up:
        candidates = [
            f"Your previous answer about {name} left the "
            f"{dimension.replace('_', ' ')} evidence unclear; what exact example, decision, "
            "or observed result can you provide?",
            *candidates,
        ]
    elif follow_up and intent in {"deepen", "increase_difficulty", "probe_tradeoff"}:
        candidates = [candidates[1], candidates[2], candidates[0]]
    start = 0 if verification_follow_up else len(previous_questions) % len(candidates)
    for offset in range(len(candidates)):
        index = (start + offset) % len(candidates)
        valid, _ = _question_validation(candidates[index], previous_questions, project)
        if valid:
            return candidates[index], index
    # This remains grounded but changes the requested evidence target when every stock variant
    # has already appeared. The interview budget prevents this branch from growing unbounded.
    wording = (
        f"For {name}, what new concrete {dimension.replace('_', ' ')} evidence involving "
        f"{technology} can you add without repeating your earlier examples?"
    )
    return wording, len(candidates)


def _dynamic_wording(
    db: Session,
    session: AssessmentSession,
    question: QuestionDefinition,
    intent: str,
    target_difficulty: float,
    asked: list[InterviewTurn],
    hosted: bool,
) -> tuple[str, str, str | None, dict[str, object], str | None]:
    project = _project_context(db, session)
    provenance = {
        "project_dimension_id": question.primary_competency_id
        if session.mode == "project_deep_dive"
        else None,
        "project_claim_refs": project.get("source_span_ids", []) if project else [],
    }
    previous_questions = [decrypt_text(item.encrypted_question) for item in asked[-6:]]
    previous_turn = next((item for item in reversed(asked) if item.encrypted_answer), None)
    previous_answer = (
        decrypt_text(previous_turn.encrypted_answer)[:1600]
        if previous_turn and previous_turn.encrypted_answer
        else ""
    )
    evidence = list(
        db.scalars(
            select(CompetencyEvidence)
            .where(
                CompetencyEvidence.session_id == session.id,
                CompetencyEvidence.competency_id == question.primary_competency_id,
                CompetencyEvidence.criterion_id == "aggregate",
            )
            .order_by(CompetencyEvidence.created_at.desc())
            .limit(2)
        )
    )
    role = get_role(session.role_id) if session.role_id else None
    request = DynamicQuestionRequest(
        context_title=_project_name(db, session) or (role.name if role else "Interview"),
        competency_id=question.primary_competency_id,
        competency_definition=_definition_for_session(session, question.primary_competency_id),
        rubric_ids=[item.id for item in question.rubric],
        mode="project_deep_dive" if session.mode == "project_deep_dive" else "adaptive_role",
        intent=intent,
        target_difficulty=target_difficulty,
        project=project,
        question_number=len(asked) + 1,
        previous_answer_excerpt=previous_answer,
        follow_up_signals=previous_turn.follow_up_signals if previous_turn else {},
        previous_evidence=[decrypt_text(item.encrypted_quote) for item in evidence],
        previous_questions=previous_questions,
    )
    prompt_hash = sha256(request.model_dump_json().encode()).hexdigest()
    if not hosted:
        fallback, variant = _fallback_question(
            question, intent, project, previous_questions, previous_answer
        )
        return (
            fallback,
            "deterministic_adaptive_fallback",
            prompt_hash,
            {"valid": True, "fallback_variant": variant, **provenance},
            "hosted_disabled",
        )
    failures: list[str] = []
    for attempt in range(2):
        attempt_request = request.model_copy(update={"retry_feedback": failures[-4:]})
        result = generate_question(get_agent_adapter(), attempt_request)
        _record_agent_call(db, session, AgentRole.INTERVIEWER, result)
        output = result.payload if isinstance(result.payload, InterviewerOutput) else None
        if output is not None:
            generated = _normalize_generated_question(output.question)
            valid, reasons = _question_validation(generated, previous_questions, project)
            if valid:
                return (
                    generated,
                    "dynamic",
                    prompt_hash,
                    {"valid": True, "attempts": attempt + 1, **provenance},
                    None,
                )
            failures.extend(reasons)
        else:
            failures.append(result.failure_code or "generation_failed")
    fallback, variant = _fallback_question(
        question, intent, project, previous_questions, previous_answer
    )
    return (
        fallback,
        "deterministic_adaptive_fallback",
        prompt_hash,
        {
            "valid": True,
            "attempts": 2,
            "reasons": failures,
            "fallback_variant": variant,
            **provenance,
        },
        failures[-1] if failures else "generation_failed",
    )


def _create_next_turn(
    db: Session,
    session: AssessmentSession,
    hosted: bool,
    intent: str = "switch_competency",
    preferred_competency_id: str | None = None,
    target_difficulty: float | None = None,
    parent_turn_id: str | None = None,
) -> None:
    states = list(
        db.scalars(
            select(SessionCompetencyState).where(SessionCompetencyState.session_id == session.id)
        )
    )
    asked = list(
        db.scalars(
            select(InterviewTurn)
            .where(InterviewTurn.session_id == session.id)
            .order_by(InterviewTurn.sequence)
        )
    )
    sequence = len(asked) + 1
    stop = stopping_reason(states, len(asked), session.question_budget)
    if session.mode == "project_deep_dive" and len(asked) >= 4:
        important = sorted(states, key=lambda item: item.role_importance, reverse=True)[:4]
        if important and all(
            item.evidence_count >= 1 and item.uncertainty <= 0.65 and item.contradiction_count == 0
            for item in important
        ):
            stop = "project_dimensions_sufficiently_assessed"
    if _active_elapsed(session) >= session.time_budget_seconds:
        stop = "time_budget_exhausted"
    if stop:
        session.status = "completed"
        session.completed_at = now()
        session.stopping_reason = stop
        db.add(
            QuestionSelectionDecision(
                session_id=session.id,
                turn_sequence=sequence,
                selected_question_id=None,
                stopping_reason=stop,
            )
        )
        return
    questions = _questions_for_session(session)
    if session.mode == "skill_gap_focus" and session.target_competency_ids:
        preferred_competency_id = session.target_competency_ids[0]
    if session.mode == "project_deep_dive" and preferred_competency_id is None and asked:
        ask_counts = {
            item.id: sum(turn.primary_competency_id == item.id for turn in asked)
            for item in PROJECT_DIMENSIONS
        }
        preferred_competency_id = min(
            PROJECT_DIMENSIONS,
            key=lambda item: (ask_counts[item.id], -item.importance),
        ).id
    preferred = tuple(
        item for item in questions if item.primary_competency_id == preferred_competency_id
    )
    if session.mode == "project_deep_dive" and not asked:
        preferred = (PROJECT_QUESTIONS[1],)
    selection = select_question(
        InterviewPolicy(session.policy),
        preferred or questions,
        states,
        set() if session.mode == "project_deep_dive" else {item.question_id for item in asked},
        _profile_relevance(db, session),
    )
    if selection.question is None:
        session.status = "completed"
        session.completed_at = now()
        session.stopping_reason = selection.stopping_reason or "no_eligible_questions"
        return
    question = selection.question
    difficulty = target_difficulty if target_difficulty is not None else question.difficulty
    wording, source, prompt_hash, validation, fallback_reason = _dynamic_wording(
        db, session, question, intent, difficulty, asked, hosted
    )
    db.add(
        QuestionSelectionDecision(
            session_id=session.id,
            turn_sequence=sequence,
            selected_question_id=question.id,
            utility_score=selection.utility,
            breakdown=selection.breakdown,
            exclusions=selection.exclusions,
        )
    )
    db.add(
        InterviewTurn(
            session_id=session.id,
            sequence=sequence,
            question_id=question.id,
            question_version=question.version,
            primary_competency_id=question.primary_competency_id,
            question_source=source,
            question_intent=intent,
            difficulty=difficulty,
            parent_turn_id=parent_turn_id,
            prompt_hash=prompt_hash,
            generation_validation=validation,
            fallback_reason=fallback_reason,
            encrypted_question=encrypt_text(wording),
            status="asked",
        )
    )


def start_or_resume_interview(db: Session, user: User, session_id: str) -> dict[str, object]:
    session = _owned_session(db, user, session_id)
    if session.status == "completed":
        return _live_payload(db, session)
    hosted = _hosted_consent(db, user)
    if session.status == "ready":
        trace_workflow(session.id, "setup")
        version = db.get(ResumeVersion, session.resume_version_id)
        if version is None:
            raise HTTPException(status_code=409, detail="Confirmed resume version is unavailable")
        redacted_text = decrypt_text(version.encrypted_redacted_text)
        spans = _span_payload(db, version, redacted_text)
        allowed = {str(item["id"]) for item in spans}
        profile = _fallback_profile(spans)
        profile_source = "fallback"
        if hosted:
            result = profile_resume(get_agent_adapter(), redacted_text, spans)
            _record_agent_call(db, session, AgentRole.PROFILE, result)
            profile_output = (
                result.payload if isinstance(result.payload, CandidateProfileOutput) else None
            )
            if profile_output is not None and _validate_profile(profile_output, allowed):
                profile, profile_source = profile_output, "model"
        db.add(
            CandidateProfile(
                session_id=session.id,
                encrypted_payload=encrypt_text(profile.model_dump_json()),
                source=profile_source,
            )
        )
        role = get_role(session.role_id) if session.role_id else None
        if role is None and session.mode != "project_deep_dive":
            raise HTTPException(status_code=409, detail="Role catalog version is unavailable")
        competency_ids = (
            [item.id for item in role.competencies]
            if role
            else [item.id for item in PROJECT_DIMENSIONS]
        )
        blueprint = _fallback_blueprint(competency_ids)
        blueprint_source = "fallback"
        if hosted:
            result = plan_interview(get_agent_adapter(), competency_ids, profile)
            _record_agent_call(db, session, AgentRole.PLANNER, result)
            blueprint_output = (
                result.payload if isinstance(result.payload, InterviewBlueprintOutput) else None
            )
            if blueprint_output is not None and _validate_blueprint(
                blueprint_output, set(competency_ids)
            ):
                blueprint, blueprint_source = blueprint_output, "model"
        db.add(
            InterviewBlueprint(
                session_id=session.id,
                encrypted_payload=encrypt_text(blueprint.model_dump_json()),
                source=blueprint_source,
            )
        )
        session.started_at = now()
        session.active_started_at = session.started_at
        session.status = "active"
        _create_next_turn(db, session, hosted)
    elif session.status == "paused":
        session.status = "active"
        session.active_started_at = now()
        if not db.scalar(
            select(InterviewTurn).where(
                InterviewTurn.session_id == session.id, InterviewTurn.status == "asked"
            )
        ):
            _create_next_turn(db, session, hosted)
    db.commit()
    db.refresh(session)
    return _live_payload(db, session)


def current_interview(db: Session, user: User, session_id: str) -> dict[str, object]:
    return _live_payload(db, _owned_session(db, user, session_id))


def clarify_interview(db: Session, user: User, session_id: str, request: str) -> dict[str, str]:
    session = _owned_session(db, user, session_id)
    if session.status != "active":
        raise HTTPException(status_code=409, detail="Interview is not active")
    turn = db.scalar(
        select(InterviewTurn).where(
            InterviewTurn.session_id == session.id, InterviewTurn.status == "asked"
        )
    )
    if turn is None:
        raise HTTPException(status_code=409, detail="No active question")
    existing = db.scalar(select(ClarificationEvent).where(ClarificationEvent.turn_id == turn.id))
    if existing is not None:
        return {"clarification": decrypt_text(existing.encrypted_response)}
    question = decrypt_text(turn.encrypted_question)
    response = f"Restated: {question} Focus on your approach, assumptions, and verification steps."
    source = "fallback"
    if _hosted_consent(db, user):
        result = phrase_question(
            get_agent_adapter(),
            f"Clarify this approved question without revealing evaluation criteria: {question}. "
            f"Candidate request: {request}",
        )
        _record_agent_call(db, session, AgentRole.INTERVIEWER, result)
        output = result.payload if isinstance(result.payload, InterviewerOutput) else None
        if output is not None:
            response, source = output.question, "model"
    db.add(
        ClarificationEvent(
            session_id=session.id,
            turn_id=turn.id,
            encrypted_request=encrypt_text(request),
            encrypted_response=encrypt_text(response),
            source=source,
        )
    )
    db.commit()
    return {"clarification": response}


def _question_for_turn(session: AssessmentSession, turn: InterviewTurn) -> QuestionDefinition:
    question = next(
        (item for item in _questions_for_session(session) if item.id == turn.question_id), None
    )
    if question is None:
        raise HTTPException(status_code=409, detail="Question catalog entry is unavailable")
    return question


def _valid_evaluation(
    evaluation: EvaluatorOutput, question: QuestionDefinition, answer: str
) -> bool:
    expected = {item.id for item in question.rubric}
    received = {item.criterion_id for item in evaluation.criteria}
    if received != expected or len(evaluation.criteria) != len(expected):
        return False
    return all(
        0 <= item.score <= 1
        and 0 <= item.start_offset <= item.end_offset <= len(answer)
        and answer[item.start_offset : item.end_offset] == item.quote
        for item in evaluation.criteria
    )


def _normalize_evaluation(
    evaluation: EvaluatorOutput,
    question: QuestionDefinition,
    answer: str,
) -> EvaluatorOutput | None:
    normalized: list[CriterionEvaluation] = []
    for criterion in question.rubric:
        candidates = [
            item
            for item in evaluation.criteria
            if item.criterion_id == criterion.id and item.quote and item.quote in answer
        ]
        if not candidates:
            return None
        selected = max(candidates, key=lambda item: item.score)
        start = answer.find(selected.quote)
        normalized.append(
            CriterionEvaluation(
                criterion_id=criterion.id,
                score=selected.score,
                start_offset=start,
                end_offset=start + len(selected.quote),
                quote=selected.quote,
            )
        )
    return evaluation.model_copy(update={"criteria": normalized})


def _apply_evaluation(
    db: Session,
    session: AssessmentSession,
    turn: InterviewTurn,
    question: QuestionDefinition,
    evaluation: EvaluatorOutput,
    answer: str,
) -> None:
    state = db.scalar(
        select(SessionCompetencyState).where(
            SessionCompetencyState.session_id == session.id,
            SessionCompetencyState.competency_id == question.primary_competency_id,
        )
    )
    if state is None:
        raise HTTPException(status_code=409, detail="Competency state is unavailable")
    previous = list(
        db.scalars(
            select(CompetencyEvidence).where(
                CompetencyEvidence.session_id == session.id,
                CompetencyEvidence.competency_id == state.competency_id,
                CompetencyEvidence.criterion_id == "aggregate",
            )
        )
    )
    novelty_family = (
        f"{question.primary_competency_id}.{turn.question_intent}"
        if session.mode == "project_deep_dive"
        else question.novelty_family
    )
    skill = SkillState(
        competency_id=state.competency_id,
        importance=state.role_importance,
        mastery=state.mastery,
        uncertainty=state.uncertainty,
        evidence_count=state.evidence_count,
        independent_evidence_count=state.independent_evidence_count,
        contradiction_count=state.contradiction_count,
        novelty_families={item.novelty_family for item in previous},
        recent_scores=[item.score for item in previous],
    )
    rubric_weights = {item.id: item.weight for item in question.rubric}
    total_weight = sum(rubric_weights.values())
    score = (
        sum(item.score * rubric_weights[item.criterion_id] for item in evaluation.criteria)
        / total_weight
    )
    reliability = evaluation.reliability
    _update_competency_state(skill, state, score, reliability, question, novelty_family)
    first = evaluation.criteria[0]
    db.add(
        CompetencyEvidence(
            session_id=session.id,
            turn_id=turn.id,
            competency_id=state.competency_id,
            criterion_id="aggregate",
            novelty_family=novelty_family,
            score=score,
            reliability=reliability,
            start_offset=first.start_offset,
            end_offset=first.end_offset,
            encrypted_quote=encrypt_text(first.quote),
        )
    )
    for item in evaluation.criteria:
        db.add(
            CompetencyEvidence(
                session_id=session.id,
                turn_id=turn.id,
                competency_id=state.competency_id,
                criterion_id=item.criterion_id,
                novelty_family=novelty_family,
                score=item.score,
                reliability=reliability,
                start_offset=item.start_offset,
                end_offset=item.end_offset,
                encrypted_quote=encrypt_text(item.quote),
            )
        )
    for competency_id, weight in question.secondary_competencies:
        secondary = db.scalar(
            select(SessionCompetencyState).where(
                SessionCompetencyState.session_id == session.id,
                SessionCompetencyState.competency_id == competency_id,
            )
        )
        if secondary is None:
            continue
        prior = list(
            db.scalars(
                select(CompetencyEvidence).where(
                    CompetencyEvidence.session_id == session.id,
                    CompetencyEvidence.competency_id == competency_id,
                    CompetencyEvidence.criterion_id == "aggregate",
                )
            )
        )
        secondary_skill = SkillState(
            competency_id=secondary.competency_id,
            importance=secondary.role_importance,
            mastery=secondary.mastery,
            uncertainty=secondary.uncertainty,
            evidence_count=secondary.evidence_count,
            independent_evidence_count=secondary.independent_evidence_count,
            contradiction_count=secondary.contradiction_count,
            novelty_families={item.novelty_family for item in prior},
            recent_scores=[item.score for item in prior],
        )
        _update_competency_state(
            secondary_skill, secondary, score, reliability * weight, question, novelty_family
        )
        db.add(
            CompetencyEvidence(
                session_id=session.id,
                turn_id=turn.id,
                competency_id=competency_id,
                criterion_id="aggregate",
                novelty_family=novelty_family,
                score=score,
                reliability=reliability * weight,
                start_offset=first.start_offset,
                end_offset=first.end_offset,
                encrypted_quote=encrypt_text(first.quote),
            )
        )


def _update_competency_state(
    skill: SkillState,
    state: SessionCompetencyState,
    score: float,
    reliability: float,
    question: QuestionDefinition,
    novelty_family: str | None = None,
) -> None:
    skill.apply_evidence(score, reliability, novelty_family or question.novelty_family)
    state.mastery = skill.mastery
    state.uncertainty = skill.uncertainty
    state.evidence_count = skill.evidence_count
    state.independent_evidence_count = skill.independent_evidence_count
    state.contradiction_count = skill.contradiction_count
    state.coverage_status = "in_progress"
    state.highest_difficulty = max(state.highest_difficulty, question.difficulty)
    state.completed = state.independent_evidence_count >= 2 and state.uncertainty <= 0.25


def _deterministic_next_action(
    session: AssessmentSession,
    turn: InterviewTurn,
    evaluation: EvaluatorOutput,
    score: float,
) -> PlannerActionOutput:
    difficulty = turn.difficulty
    action: Literal[
        "increase_difficulty",
        "verify_gap",
        "resolve_contradiction",
        "switch_competency",
        "switch_dimension",
        "project_probe",
        "verify_claim",
        "probe_tradeoff",
        "debug_failure",
        "validate_outcome",
    ]
    if evaluation.contradiction_signals:
        action, difficulty = "resolve_contradiction", max(0.25, difficulty - 0.1)
    elif score < 0.45 or evaluation.answer_completeness < 0.5:
        action = (
            "switch_dimension"
            if session.mode == "project_deep_dive" and turn.parent_turn_id
            else "verify_gap"
        )
        difficulty = max(0.25, difficulty - 0.1)
    elif score >= 0.78 and evaluation.reliability >= 0.65 and turn.difficulty < 0.65:
        action, difficulty = "increase_difficulty", min(0.95, difficulty + 0.15)
    elif session.mode == "project_deep_dive":
        action = "switch_dimension" if turn.parent_turn_id else "project_probe"
    else:
        action = "switch_competency"
    return PlannerActionOutput(
        action=action,
        target_competency_id=turn.primary_competency_id,
        target_difficulty=difficulty,
        reason_codes=[action],
    )


def _plan_after_answer(
    db: Session,
    session: AssessmentSession,
    turn: InterviewTurn,
    evaluation: EvaluatorOutput,
    score: float,
    hosted: bool,
) -> PlannerActionOutput:
    approved = _deterministic_next_action(session, turn, evaluation, score)
    proposed = approved
    source = "fallback"
    if hosted:
        role = get_role(session.role_id) if session.role_id else None
        competency_ids = (
            [item.id for item in role.competencies]
            if role
            else [item.id for item in PROJECT_DIMENSIONS]
        )
        context = json.dumps(
            {
                "active_competency_ids": competency_ids,
                "mode": session.mode,
                "current_competency_id": turn.primary_competency_id,
                "current_difficulty": turn.difficulty,
                "validated_score": score,
                "reliability": evaluation.reliability,
                "answer_completeness": evaluation.answer_completeness,
                "detected_gaps": evaluation.detected_gaps,
                "contradiction_signals": evaluation.contradiction_signals,
                "safe_follow_up_intents": evaluation.follow_up_intents,
            }
        )
        result = plan_next_action(get_agent_adapter(), context)
        _record_agent_call(db, session, AgentRole.PLANNER, result)
        output = result.payload if isinstance(result.payload, PlannerActionOutput) else None
        if output is not None and output.target_competency_id in competency_ids:
            proposed, source = output, "model"
            safe_actions = set(evaluation.follow_up_intents) | {approved.action}
            if output.action in safe_actions and output.action != "finish":
                approved = output
    db.add(
        PlannerAction(
            session_id=session.id,
            after_turn_id=turn.id,
            proposed_action=proposed.action,
            approved_action=approved.action,
            target_competency_id=approved.target_competency_id,
            target_difficulty=approved.target_difficulty,
            reason_codes=approved.reason_codes,
            source=source,
        )
    )
    return approved


def submit_answer(
    db: Session, user: User, session_id: str, answer: str, idempotency_key: str
) -> dict[str, object]:
    session = _owned_session(db, user, session_id)
    previous_submission = db.scalar(
        select(InterviewTurn).where(
            InterviewTurn.session_id == session.id,
            InterviewTurn.idempotency_key == idempotency_key,
        )
    )
    if previous_submission is not None:
        return _live_payload(db, session)
    if session.status != "active":
        raise HTTPException(status_code=409, detail="Interview is not active")
    turn = db.scalar(
        select(InterviewTurn)
        .where(InterviewTurn.session_id == session.id, InterviewTurn.status == "asked")
        .order_by(InterviewTurn.sequence.desc())
    )
    if turn is None:
        raise HTTPException(status_code=409, detail="No question is waiting for an answer")
    question = _question_for_turn(session, turn)
    trace_workflow(session.id, "answer", turn.id)
    hosted = _hosted_consent(db, user)
    turn.encrypted_answer = encrypt_text(answer)
    turn.idempotency_key = idempotency_key
    turn.answered_at = now()
    turn.status = "answered"
    next_action: PlannerActionOutput | None = None
    if hosted:
        rubric = json.dumps(
            [{"id": item.id, "description": item.description} for item in question.rubric]
        )
        result = evaluate_answer(
            get_agent_adapter(), decrypt_text(turn.encrypted_question), answer, rubric
        )
        _record_agent_call(db, session, AgentRole.EVALUATOR, result)
        evaluation_output = result.payload if isinstance(result.payload, EvaluatorOutput) else None
        normalized_evaluation = (
            _normalize_evaluation(evaluation_output, question, answer)
            if evaluation_output is not None
            else None
        )
        if normalized_evaluation is not None and _valid_evaluation(
            normalized_evaluation, question, answer
        ):
            evaluation_output = normalized_evaluation
            _apply_evaluation(db, session, turn, question, evaluation_output, answer)
            weights = {item.id: item.weight for item in question.rubric}
            score = sum(
                item.score * weights[item.criterion_id] for item in evaluation_output.criteria
            ) / sum(weights.values())
            turn.follow_up_signals = {
                "detected_gaps": evaluation_output.detected_gaps,
                "possible_misconceptions": evaluation_output.possible_misconceptions,
                "contradiction_signals": evaluation_output.contradiction_signals,
                "answer_completeness": evaluation_output.answer_completeness,
            }
            next_action = _plan_after_answer(db, session, turn, evaluation_output, score, hosted)
            turn.status = "evaluated"
        else:
            turn.status = "evaluated_without_evidence"
    else:
        turn.status = "evaluated_without_evidence"
    _create_next_turn(
        db,
        session,
        hosted,
        intent=next_action.action if next_action else "switch_competency",
        preferred_competency_id=(
            next_action.target_competency_id
            if next_action and next_action.action not in {"switch_competency", "switch_dimension"}
            else None
        ),
        target_difficulty=next_action.target_difficulty if next_action else None,
        parent_turn_id=turn.id,
    )
    db.commit()
    db.refresh(session)
    return _live_payload(db, session)


def pause_interview(db: Session, user: User, session_id: str) -> dict[str, object]:
    session = _owned_session(db, user, session_id)
    if session.status != "active":
        raise HTTPException(status_code=409, detail="Only an active interview can be paused")
    _stop_active_clock(session)
    session.status = "paused"
    db.commit()
    return _live_payload(db, session)


def finish_interview(db: Session, user: User, session_id: str) -> dict[str, object]:
    session = _owned_session(db, user, session_id)
    if session.status not in {"active", "paused"}:
        raise HTTPException(status_code=409, detail="Interview is already finished")
    if session.status == "active":
        _stop_active_clock(session)
    current_turn = db.scalar(
        select(InterviewTurn).where(
            InterviewTurn.session_id == session.id, InterviewTurn.status == "asked"
        )
    )
    if current_turn is not None:
        current_turn.status = "abandoned"
    session.status = "completed"
    session.completed_at = now()
    session.stopping_reason = "candidate_finished"
    db.add(
        QuestionSelectionDecision(
            session_id=session.id,
            turn_sequence=len(
                list(
                    db.scalars(select(InterviewTurn).where(InterviewTurn.session_id == session.id))
                )
            )
            + 1,
            selected_question_id=None,
            stopping_reason=session.stopping_reason,
        )
    )
    db.commit()
    from app.application.reports import ensure_report

    ensure_report(db, user, session)
    db.commit()
    return _live_payload(db, session)
