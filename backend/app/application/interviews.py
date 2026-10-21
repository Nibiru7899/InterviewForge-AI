import json
import math
import re
import unicodedata
from dataclasses import replace
from datetime import UTC, datetime
from hashlib import sha256
from typing import Any, Literal, cast

from fastapi import HTTPException
from pydantic import TypeAdapter
from sqlalchemy import select, true
from sqlalchemy.orm import Session

from app.agents.accounting import call_metadata
from app.agents.contracts import (
    AnswerEvidenceSpan,
    CandidateProfileOutput,
    CriterionEvaluation,
    DynamicQuestionRequest,
    EvaluatorOutput,
    InterviewBlueprintOutput,
    InterviewerOutput,
    PlannerActionOutput,
)
from app.agents.deepseek import AgentRole, InvocationResult, deadline_seconds, shared_deadline
from app.agents.provider import get_agent_adapter, owned_adapter
from app.agents.services import (
    evaluate_answer,
    generate_question,
    phrase_question,
    plan_interview,
)
from app.application.candidate_context import anchor_payload, register_topics
from app.application.contradictions import conflict_context, open_conflicts, reconcile_evidence
from app.application.profiles import confirmed_profile
from app.assessment.objectives import (
    METHODS,
    Objective,
    familiarity_for,
    repeats,
    select_objective,
    topics_for_session,
    validate_objective,
)
from app.assessment.project_dimensions import (
    PROJECT_DIMENSIONS,
    PROJECT_QUESTIONS,
    get_project_dimension,
)
from app.assessment.questions import QuestionDefinition, RubricCriterion, get_questions
from app.assessment.ranker import stopping_reason
from app.assessment.skill_state import SkillState
from app.config import get_settings
from app.infrastructure.crypto import decrypt_bound, decrypt_text, encrypt_text
from app.infrastructure.models import (
    AgentCall,
    AssessmentSession,
    CandidateProfile,
    ClarificationEvent,
    CompetencyEvidence,
    Consent,
    EvidenceContradiction,
    InterviewBlueprint,
    InterviewOperation,
    InterviewTurn,
    PlannerAction,
    QuestionSelectionDecision,
    ResumeSpan,
    ResumeVersion,
    SessionCompetencyState,
    User,
    new_id,
    now,
)
from app.interviews.fallbacks import scenario_prompts
from app.resumes.structured import CandidateResume
from app.roles.catalog import get_role
from app.roles.openings import OPENINGS


def _owned_session(db: Session, user: User, session_id: str) -> AssessmentSession:
    session = db.get(AssessmentSession, session_id)
    if session is None or session.user_id != user.id:
        raise HTTPException(status_code=404, detail="Session not found")
    return session


def _record_agent_call(
    db: Session, session: AssessmentSession, role: AgentRole, result: InvocationResult
) -> AgentCall:
    call = AgentCall(
        session_id=session.id,
        operation_id=db.scalar(
            select(InterviewOperation.id).where(
                InterviewOperation.session_id == session.id,
                InterviewOperation.active_slot == 1,
            )
        ),
        agent_role=role.value,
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
        schema_valid=result.payload is not None,
        fallback_used=result.payload is None,
    )
    db.add(call)
    return call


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
    from app.application.consent import hosted_allowed

    return hosted_allowed(db, user.id)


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
    if set(blueprint.competency_ids) != competency_ids or len(blueprint.competency_ids) != len(
        competency_ids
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
        "generation_message": None,
        "turn": None,
    }
    if turn:
        definitions = role.competencies if role else PROJECT_DIMENSIONS
        payload["turn"] = {
            "id": turn.id,
            "sequence": turn.sequence,
            "category": next(
                (item.name for item in definitions if item.id == turn.primary_competency_id),
                "Interview question",
            ),
            "question": decrypt_text(turn.encrypted_question),
        }
        payload["generation_state"] = (
            "standard_fallback" if turn.question_source != "dynamic" else "dynamic"
        )
        if turn.question_source != "dynamic":
            consent = db.scalar(select(Consent).where(Consent.user_id == session.user_id))
            payload["generation_message"] = _generation_message(
                turn.fallback_reason, bool(consent and consent.hosted_processing)
            )
        if turn.parent_turn_id:
            previous = db.get(InterviewTurn, turn.parent_turn_id)
            if previous and previous.status == "evaluated_without_evidence":
                provenance = previous.follow_up_signals.get("criterion_provenance")
                payload["generation_message"] = (
                    "Some criteria need more evidence. No gap was inferred from missing evidence. "
                    if previous.follow_up_signals.get("criterion_observations")
                    else (
                        "The Evaluator evidence failed validation. No technical gap was inferred. "
                        if isinstance(provenance, dict)
                        and provenance.get("failure_code") == "evidence_validation_rejected"
                        else "Your previous answer could not be evaluated. "
                        "No technical gap was inferred. "
                    )
                ) + str(payload["generation_message"] or "")
    return payload


def _generation_message(reason: str | None, hosted_enabled: bool = False) -> str:
    if reason == "reviewed_transfer_scenario":
        return "Using a reviewed transfer scenario. Assessment evidence is evaluated separately."
    if reason and any(
        marker in reason
        for marker in ("does_not_", "repeats_", "unsupported_", "empty_", "question_validation")
    ):
        return (
            "The AI question failed validation. This is a saved offline question, "
            "not a validated AI follow-up."
        )
    if reason == "timeout":
        return "AI generation took too long. Using a standard interview question."
    if reason in {"rate_limited", "provider_temporarily_suppressed"}:
        return "The AI provider is busy. Using a standard interview question."
    if reason in {
        "candidate_limit",
        "budget_unavailable",
        "budget_exhausted",
        "budget_policy_unverified",
        "budget_model_mismatch",
        "budget_usage_bound_exceeded",
        "budget_duplicate",
    }:
        return "AI admission was denied by the budget policy. Using a standard interview question."
    if hosted_enabled and reason in {
        "model_unavailable",
        "provider_rejected",
        "invalid_output",
        "missing_api_key",
    }:
        return (
            "The AI provider is unavailable or returned invalid output. "
            "Using a standard interview question."
        )
    return "Using offline interview mode for this question."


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
    from app.application.project_context import session_project

    payload = session_project(db, session, require_confirmed=True)
    if payload is None:
        return None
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
    if any(repeats(normalized, old) for old in previous_questions):
        failures.append("repeats_previous_question")
    if project:
        from app.agents.grounding import (
            hypothetical_context,
            positive_technology,
            project_claim_failures,
        )

        failures.extend(project_claim_failures(normalized, project))
        grounding = " ".join(
            str(value)
            for key, value in project.items()
            if key
            in {
                "name",
                "description",
                "technologies",
                "contribution",
                "architecture",
                "candidate_statements",
            }
        ).lower()
        terms = {term.strip(".,:;()[]") for term in grounding.split() if len(term) >= 4}
        if terms and not any(term in lowered for term in terms):
            failures.append("unsupported_project_grounding")
        # A named technology that is absent from the confirmed project is an
        # unsupported factual assertion, even when the project name appears.
        project_technologies = project.get("technologies", [])
        if not isinstance(project_technologies, list):
            project_technologies = []
        allowed_named_terms = (
            {
                term.casefold()
                for value in project_technologies
                for term in re.findall(r"[A-Za-z0-9]+", str(value))
            }
            | set(re.findall(r"[a-z0-9]+", grounding))
            | terms
            | {str(project.get("name", "")).casefold()}
        )
        generic_words = {
            "a",
            "an",
            "and",
            "api",
            "for",
            "how",
            "in",
            "what",
            "why",
            "which",
        }
        named_terms = {
            match.group().casefold()
            for match in re.finditer(r"\b[A-Z][A-Za-z0-9]+\b", normalized)
            if match.start() != 0
            and match.group().casefold() not in generic_words
            and not hypothetical_context(normalized, match.start())
            and not re.search(
                r"\b(?:not use|without|avoid\w*)\s*$", normalized[: match.start()], re.I
            )
        }
        if any(
            not positive_technology(term, [grounding]) for term in named_terms - allowed_named_terms
        ):
            failures.append("unsupported_project_claim")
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


def _criterion_followup_context(
    previous_turn: InterviewTurn | None, objective: Objective | None
) -> dict[str, object]:
    if not get_settings().criterion_targeted_followups or not previous_turn or not objective:
        return {}
    target = (previous_turn.follow_up_signals or {}).get("criterion_target")
    if (
        not isinstance(target, dict)
        or objective.competency_id != previous_turn.primary_competency_id
        or objective.topic.id != (previous_turn.assessment_objective or {}).get("subtopic_id")
        or objective.method != target.get("method")
        or objective.intent != "verify_gap"
    ):
        return {}
    return target


def _answer_followup_context(db: Session, previous: InterviewTurn | None) -> dict[str, object]:
    """Only accepted evidence is described as evidence; answer text stays untrusted."""
    if previous is None:
        return {}
    rows = list(
        db.scalars(
            select(CompetencyEvidence)
            .where(
                CompetencyEvidence.turn_id == previous.id,
                CompetencyEvidence.session_id == previous.session_id,
                CompetencyEvidence.criterion_id != "aggregate",
                CompetencyEvidence.reliability > 0,
            )
            .order_by(CompetencyEvidence.criterion_id, CompetencyEvidence.id)
            .limit(3)
        )
    )
    observations = previous.follow_up_signals.get("criterion_observations", {})
    criteria = observations.get("criteria", []) if isinstance(observations, dict) else []
    return {
        "version": "answer-followup.v1",
        "source_turn_id": previous.id,
        "evaluation_state": "accepted"
        if previous.status == "evaluated"
        else "partial"
        if previous.follow_up_signals.get("criterion_observations")
        else "unavailable",
        "previous_question": decrypt_text(previous.encrypted_question)[:600],
        "accepted_criterion_evidence": [
            {"criterion_id": row.criterion_id, "quote": decrypt_text(row.encrypted_quote)[:240]}
            for row in rows
        ],
        "criteria_needing_evidence": [
            item["criterion_id"]
            for item in criteria
            if isinstance(item, dict) and item.get("status") in {"unobserved", "ambiguous"}
        ],
    }


# Heuristic relevance checks. A question failing only these is still safe: one bounded
# question, no leaked internals, no repeat and no unsupported project claim.
_SOFT_REASONS = frozenset(
    {
        "does_not_test_selected_subtopic",
        "does_not_test_evidence_objective",
        "does_not_test_selected_scenario",
        "not_an_observable_evidence_probe",
        "missing_selected_project",
    }
)

_RETRY_HINTS = {
    "not_one_bounded_question": (
        "Write exactly one question of 20-600 characters with one question mark."
    ),
    "reveals_assessment_internals": "Do not mention rubrics, scores, mastery or uncertainty.",
    "repeats_previous_question": "Ask about a different aspect than the earlier questions.",
    "empty_technical_probe": (
        "Name a concrete mechanism or observable scenario, not only the topic."
    ),
    "does_not_test_selected_subtopic": (
        "Name the selected subtopic or its core mechanism explicitly."
    ),
    "does_not_test_evidence_objective": (
        "Use wording from evidence_probe_terms that matches the approved method."
    ),
    "not_an_observable_evidence_probe": (
        "Begin with how, why, which, what, walk through, describe or explain."
    ),
    "missing_selected_project": "Mention the selected project by name.",
    "unsupported_project_claim": "Do not add tools or facts that are not in the confirmed project.",
    "unsupported_project_grounding": "Ground the question in the confirmed project facts only.",
    "does_not_reconcile_open_conflict": (
        "Quote the earlier and later statements and ask the candidate to reconcile them."
    ),
}


def _retry_hints(failures: list[str]) -> list[str]:
    hints: list[str] = []
    for code in failures:
        hint = _RETRY_HINTS.get(code, code)
        if hint not in hints:
            hints.append(hint)
    return hints[-4:]


def _dynamic_wording(
    db: Session,
    session: AssessmentSession,
    question: QuestionDefinition,
    intent: str,
    target_difficulty: float,
    asked: list[InterviewTurn],
    hosted: bool,
    objective: Objective | None = None,
    history: list[InterviewTurn] | None = None,
    previous_questions: list[str] | None = None,
) -> tuple[str, str, str | None, dict[str, object], str | None]:
    project = _project_context(db, session)
    if session.mode == "combined_adaptive" and objective and objective.project_ref is None:
        project = None
    project_name = str(project["name"]) if project and project.get("name") else None
    provenance = {
        "project_dimension_id": question.primary_competency_id
        if session.mode == "project_deep_dive"
        else None,
        "project_claim_refs": project.get("source_span_ids", []) if project else [],
    }
    history = history if history is not None else _candidate_question_history(db, session)
    previous_questions = (
        previous_questions
        if previous_questions is not None
        else [decrypt_text(item.encrypted_question) for item in history]
    )
    previous_turn = next((item for item in reversed(asked) if item.encrypted_answer), None)
    previous_answer = (
        decrypt_text(previous_turn.encrypted_answer)[:1600]
        if previous_turn and previous_turn.encrypted_answer
        else ""
    )
    answer_context = _answer_followup_context(db, previous_turn)
    criterion_context = _criterion_followup_context(previous_turn, objective)
    fallback_template = question.template
    same_topic = bool(
        previous_turn
        and objective
        and objective.topic.id == (previous_turn.assessment_objective or {}).get("subtopic_id")
        and objective.competency_id == previous_turn.primary_competency_id
    )
    if same_topic and intent in {"verify_gap", "increase_difficulty", "deepen", "project_probe"}:
        # The approved technical probe still owns the question. Never turn an
        # unvalidated answer into a technical fact or invent a missing criterion.
        from app.interviews.probes import PROBES

        probe = PROBES.get(objective.topic.id) if objective else None
        if probe and objective:
            from app.interviews.fallbacks import FOLLOWUP_VERSION, FOLLOWUPS

            focus = probe[1]
            followups = {
                "mechanism": (
                    f"For {focus}, walk through one concrete input and the intermediate "
                    "steps in your proposed approach?"
                ),
                "decision": (
                    f"For {focus}, which assumption in your previous approach "
                    "would make an alternative preferable?"
                ),
                "diagnosis": (
                    f"For {focus}, what observation would distinguish your earlier "
                    "explanation from a competing cause of the failure?"
                ),
                "validation": (
                    f"For {focus}, what controlled test of your previous approach would "
                    "separate a correct result from a misleading one?"
                ),
            }
            fallback_template = FOLLOWUPS.get(objective.topic.id, {}).get(
                objective.method, followups[objective.method]
            )
            provenance["followup_policy"] = "answer-followup.v1"
            if objective.method in FOLLOWUPS.get(objective.topic.id, {}):
                provenance["technical_followup_version"] = FOLLOWUP_VERSION
            if project_name:
                fallback_template = (
                    f"In {project_name}, " + fallback_template[0].lower() + fallback_template[1:]
                )
        else:
            fallback_template = (
                "To clarify your previous answer, "
                + question.template[0].lower()
                + question.template[1:]
            )
        accepted = answer_context.get("accepted_criterion_evidence", [])
        if isinstance(accepted, list):
            supporting = next(
                (
                    item
                    for item in accepted
                    if isinstance(item, dict)
                    and (
                        not criterion_context
                        or item.get("criterion_id") == criterion_context.get("criterion_id")
                    )
                ),
                None,
            )
            if supporting:
                quote = re.sub(r"[?\n\r]", " ", str(supporting["quote"]))[:100]
                fallback_template = (
                    f"You said '{quote}'; " + fallback_template[0].lower() + fallback_template[1:]
                )
        if len(fallback_template) > 600:
            fallback_template = question.template
    evidence = list(
        db.scalars(
            select(CompetencyEvidence)
            .where(
                CompetencyEvidence.session_id == session.id,
                CompetencyEvidence.competency_id == question.primary_competency_id,
                CompetencyEvidence.criterion_id == "aggregate",
            )
            .order_by(CompetencyEvidence.created_at.desc(), CompetencyEvidence.id.desc())
            .limit(2)
        )
    )
    role = get_role(session.role_id) if session.role_id else None
    claims: list[dict[str, object]] = []
    if objective and not project:
        state = db.scalar(
            select(SessionCompetencyState).where(
                SessionCompetencyState.session_id == session.id,
                SessionCompetencyState.competency_id == objective.competency_id,
            )
        )
        signal = state.familiarity.get(objective.topic.id, {}) if state else {}
        span_ids = signal.get("source_span_ids", []) if isinstance(signal, dict) else []
        additions = signal.get("reviewed_additions", []) if isinstance(signal, dict) else []
        if isinstance(additions, list):
            claims.extend(
                {"text": str(value)[:500], "source_type": "USER_CONFIRMED_ADDITION"}
                for value in additions[:5]
            )
        version = (
            db.get(ResumeVersion, session.resume_version_id) if session.resume_version_id else None
        )
        if version and isinstance(span_ids, list) and span_ids:
            text = decrypt_text(version.encrypted_redacted_text)
            for span in db.scalars(
                select(ResumeSpan)
                .where(ResumeSpan.resume_version_id == version.id, ResumeSpan.id.in_(span_ids))
                .order_by(ResumeSpan.start_offset)
                .limit(5)
            ):
                claims.append(
                    {"span_id": span.id, "text": text[span.start_offset : span.end_offset][:500]}
                )
    request = DynamicQuestionRequest(
        context_title=project_name or (role.name if role else "Interview"),
        competency_id=question.primary_competency_id,
        competency_definition=_definition_for_session(session, question.primary_competency_id),
        rubric_ids=[item.id for item in question.rubric],
        mode=cast(
            Literal["adaptive_role", "project_deep_dive", "combined_adaptive"],
            (
                session.mode
                if session.mode in {"project_deep_dive", "combined_adaptive"}
                else "adaptive_role"
            ),
        ),
        intent=intent,
        target_difficulty=target_difficulty,
        project=project,
        question_number=len(asked) + 1,
        previous_answer_excerpt=previous_answer,
        follow_up_signals={
            "answer_context": answer_context,
            **(
                {"criterion_target": _criterion_followup_context(previous_turn, objective)}
                if _criterion_followup_context(previous_turn, objective)
                else {}
            ),
            "answer_completeness": (previous_turn.follow_up_signals or {}).get(
                "answer_completeness"
            )
            if previous_turn
            else None,
            "open_conflicts": conflict_context(
                db, open_conflicts(db, session.id, question.primary_competency_id)
            ),
        },
        previous_evidence=[decrypt_text(item.encrypted_quote)[:500] for item in evidence],
        # Full history still screens novelty locally; hosted context is bounded.
        previous_questions=[wording[:240] for wording in previous_questions[-12:]],
        assessment_objective=objective.payload() if objective else {},
        evaluation_criteria=[
            {"id": item.id, "description": item.description, "weight": item.weight}
            for item in question.rubric
        ],
        confirmed_resume_claims=claims[:5],
        wording_requirements={
            "approved_reference_question": fallback_template,
            "approved_method": objective.method if objective else question.question_family,
            "min_characters": 20,
            "max_characters": 600,
            "question_marks": 1,
            "subtopic": objective.topic.name if objective else question.primary_competency_id,
            "technical_specificity": (
                "Use a concrete mechanism or observable scenario; natural synonyms are welcome."
            ),
            "evidence_probe_terms": list(METHODS[objective.method][1]) if objective else [],
            "selected_project_name": project_name,
        },
    )
    prompt_hash = sha256(request.model_dump_json().encode()).hexdigest()
    from app.application.consent import hosted_allowed

    if not hosted or not hosted_allowed(db, session.user_id):
        fallback, variant = (
            (fallback_template, 0)
            if objective
            else _fallback_question(question, intent, project, previous_questions, previous_answer)
        )
        valid, reasons = _question_validation(fallback, previous_questions, project)
        if objective:
            reasons.extend(validate_objective(fallback, objective, project_name))
        valid = valid and not reasons
        return (
            fallback,
            "deterministic_adaptive_fallback",
            prompt_hash,
            {"valid": valid, "reasons": reasons, "fallback_variant": variant, **provenance},
            "hosted_disabled",
        )
    failures: list[str] = []
    # Up to three generations: rejected wording gets specific corrective hints. Provider
    # failures (timeout, budget, HTTP errors) are never retried, except one retry of
    # malformed output. Wording that passes every safety check but misses only a
    # heuristic relevance keyword check is kept (never an unsafe question) instead of
    # dropping the learner to a stock offline question.
    adapter = owned_adapter(
        get_agent_adapter(), session.user_id, f"question:{session.id}:{len(previous_questions)}"
    )
    attempts_made = 0
    relaxed: tuple[str, list[str], Any] | None = None
    # A follow-up may refer to what the candidate just said (attributed to them), so
    # their previous answer counts as grounding alongside the confirmed project facts.
    grounded_project = (
        {**project, "candidate_statements": previous_answer}
        if project and previous_answer
        else project
    )
    for attempt in range(3):
        attempts_made += 1
        attempt_request = request.model_copy(update={"retry_feedback": _retry_hints(failures)})
        result = generate_question(adapter, attempt_request)
        call = _record_agent_call(db, session, AgentRole.INTERVIEWER, result)
        call.application_accepted, call.fallback_used = False, True
        output = result.payload if isinstance(result.payload, InterviewerOutput) else None
        if output is not None:
            generated = _normalize_generated_question(output.question)
            valid, reasons = _question_validation(generated, previous_questions, grounded_project)
            if objective:
                reasons.extend(validate_objective(generated, objective, project_name))
                valid = valid and not reasons
            if intent == "resolve_contradiction" and request.follow_up_signals.get(
                "open_conflicts"
            ):
                if not (
                    "earlier" in generated.casefold()
                    and "later" in generated.casefold()
                    and any(
                        term in generated.casefold()
                        for term in ("reconcile", "conflict", "contradict")
                    )
                ):
                    reasons.append("does_not_reconcile_open_conflict")
                    valid = False
            if valid:
                call.application_accepted, call.fallback_used = True, False
                return (
                    generated,
                    "dynamic",
                    prompt_hash,
                    {"valid": True, "attempts": attempts_made, **provenance},
                    None,
                )
            failures.extend(reasons)
            call.failure_code = reasons[0] if reasons else "question_validation_failed"
            if reasons and all(reason in _SOFT_REASONS for reason in reasons):
                if relaxed is None or len(reasons) <= len(relaxed[1]):
                    relaxed = (generated, list(reasons), call)
                if attempt >= 1:
                    break
        else:
            failures.append(result.failure_code or "generation_failed")
            if result.failure_code != "invalid_output" or attempt >= 1:
                break
    if relaxed is not None:
        generated, soft_reasons, accepted_call = relaxed
        accepted_call.application_accepted, accepted_call.fallback_used = True, False
        accepted_call.failure_code = None
        return (
            generated,
            "dynamic",
            prompt_hash,
            {
                "valid": True,
                "attempts": attempts_made,
                "relaxed": True,
                "soft_reasons": soft_reasons,
                **provenance,
            },
            None,
        )
    fallback, variant = (
        (fallback_template, 0)
        if objective
        else _fallback_question(question, intent, project, previous_questions, previous_answer)
    )
    valid, reasons = _question_validation(fallback, previous_questions, project)
    if objective:
        reasons.extend(validate_objective(fallback, objective, project_name))
    valid = valid and not reasons
    return (
        fallback,
        "deterministic_adaptive_fallback",
        prompt_hash,
        {
            "valid": valid,
            "attempts": attempts_made,
            "reasons": [*failures, *reasons],
            "fallback_variant": variant,
            **provenance,
        },
        failures[-1] if failures else "generation_failed",
    )


def _candidate_question_history(db: Session, session: AssessmentSession) -> list[InterviewTurn]:
    turns = list(
        db.scalars(
            select(InterviewTurn)
            .join(AssessmentSession)
            .where(AssessmentSession.user_id == session.user_id)
            .order_by(InterviewTurn.asked_at, InterviewTurn.sequence, InterviewTurn.id)
        )
    )
    # Ensure the current session is last for answer-driven selection and prompts.
    return [item for item in turns if item.session_id != session.id] + [
        item for item in turns if item.session_id == session.id
    ]


def _objective_question(
    reference: QuestionDefinition,
    objective: Objective,
    project_name: str | None,
    project: dict[str, object] | None = None,
    learning_purpose: str | None = None,
) -> QuestionDefinition:
    subject = objective.topic.name.casefold()
    if project_name:
        subject = {
            "project.ownership": "your personal contribution",
            "project.architecture": "the component and data flow",
            "project.technical-depth": "the core technology implementation",
            "project.decisions": "the key design decision",
            "project.debugging": "failure diagnosis",
            "project.validation": "outcome validation",
        }.get(objective.competency_id, subject)
    context = f"in {project_name}" if project_name else "in a realistic implementation"
    scenario = {
        "normal_operation": "normal operation",
        "changed_constraints": "a hypothetical tenfold increase in workload",
        "edge_case": "a hypothetical edge case at a component boundary",
    }[objective.scenario]
    prompts = {
        "mechanism": f"How does {subject} work {context} during {scenario}?",
        "decision": (
            f"Why would you choose one approach to {subject} over an alternative "
            f"{context} under {scenario}?"
        ),
        "diagnosis": (
            f"How would you diagnose a failure involving {subject} {context} under {scenario}?"
        ),
        "validation": f"How would you test and verify {subject} {context} under {scenario}?",
    }
    prompts = (
        scenario_prompts(objective.topic.id, objective.topic.name, objective.scenario) or prompts
    )
    if learning_purpose == "learning_reassessment":
        from app.learning.transfer import prompts as transfer_prompt

        transferred = transfer_prompt(objective.topic.id, objective.method, objective.scenario)
        if transferred is None:
            raise HTTPException(409, "A reviewed fresh transfer scenario is unavailable")
        prompts = {
            **prompts,
            objective.method: (
                f"For {objective.topic.name.lower()}, consider this situation: {transferred}"
            ),
        }
    if project_name and objective.competency_id.startswith("project."):
        facts = project or {}
        technologies = facts.get("technologies", [])
        technology = (
            str(technologies[0])
            if isinstance(technologies, list) and technologies
            else "a confirmed component"
        )
        contribution = str(
            facts.get("contribution") or "the contribution described in your confirmed project"
        )[:160]
        metrics = facts.get("evaluation_metrics") or facts.get("metrics") or []
        metric = str(metrics[0]) if isinstance(metrics, list) and metrics else "the reported result"
        project_prompts = {
            "project.ownership": {
                "mechanism": (
                    f"In {project_name}, explain which implementation steps were "
                    f"personally yours, using '{contribution}' as context?"
                ),
                "decision": (
                    f"For {project_name}, why was your contribution different from reusing "
                    f"{technology}, and what work can you demonstrate?"
                ),
                "diagnosis": (
                    f"In {project_name}, how would you identify whether a defect came from "
                    f"your contribution or a reused component?"
                ),
                "validation": (
                    f"Which change or experiment would verify your personal contribution "
                    f"to {project_name}?"
                ),
            },
            "project.architecture": {
                "mechanism": (
                    f"For {project_name}, walk through the component and data flow around "
                    f"{technology}?"
                ),
                "decision": (
                    f"In {project_name}, why choose the confirmed component boundary "
                    f"around {technology} rather than combine stages?"
                ),
                "diagnosis": (
                    f"If a component returned an empty output in {project_name}, how would "
                    f"you inspect its interface boundary?"
                ),
                "validation": (
                    f"How would you test the data flow between two confirmed components of "
                    f"{project_name}?"
                ),
            },
            "project.technical-depth": {
                "mechanism": (
                    f"In {project_name}, explain an internal implementation mechanism of "
                    f"{technology} that you actually used?"
                ),
                "decision": (
                    f"For {project_name}, why choose your implementation approach using "
                    f"{technology} over an alternative?"
                ),
                "diagnosis": (
                    f"In {project_name}, how would you debug an incorrect intermediate "
                    f"output from {technology}?"
                ),
                "validation": (
                    f"How would you verify the implementation behavior of {technology} in "
                    f"{project_name} on a small known input?"
                ),
            },
            "project.decisions": {
                "mechanism": (
                    f"In {project_name}, explain how a confirmed design choice affects "
                    f"resource use?"
                ),
                "decision": (
                    f"For {project_name}, why did you choose {technology}, and which "
                    f"alternative trade-off mattered most?"
                ),
                "diagnosis": (
                    f"If a design choice underperformed in {project_name}, how would you "
                    f"diagnose the rejected assumption?"
                ),
                "validation": (
                    f"How would you measure whether the design decision to use "
                    f"{technology} was justified in {project_name}?"
                ),
            },
            "project.debugging": {
                "mechanism": (
                    f"In {project_name}, explain how you would isolate a failure around "
                    f"{technology}?"
                ),
                "decision": (
                    f"In {project_name}, why debug one failing stage before replacing {technology}?"
                ),
                "diagnosis": (
                    f"If {technology} produced an incorrect output in {project_name}, how "
                    f"would you reproduce and diagnose the failure?"
                ),
                "validation": (
                    f"How would you test that a fix for a {technology} failure in "
                    f"{project_name} prevents recurrence?"
                ),
            },
            "project.validation": {
                "mechanism": (
                    f"For {project_name}, explain how {metric} measures the outcome and "
                    f"what it cannot establish?"
                ),
                "decision": (
                    f"For {project_name}, why use {metric} rather than an alternative "
                    f"measure to validate outcomes?"
                ),
                "diagnosis": (
                    f"If {metric} looked good despite incorrect outputs in {project_name}, "
                    f"how would you diagnose that evaluation mismatch?"
                ),
                "validation": (
                    f"How would you validate {metric} against an independent baseline for "
                    f"{project_name}?"
                ),
            },
        }
        prompts = project_prompts[objective.competency_id]
        confirmed_technologies = (
            {str(item).casefold() for item in technologies}
            if isinstance(technologies, list)
            else set()
        )
        if {"whisper", "lora"} <= confirmed_technologies:
            if objective.competency_id == "project.technical-depth":
                prompts = {
                    "mechanism": (
                        f"In {project_name}, explain which parameters LoRA adds to Whisper "
                        "and which base-model parameters stay frozen?"
                    ),
                    "decision": (
                        f"For {project_name}, why choose the LoRA implementation rather than "
                        "fully fine-tuning Whisper, considering memory and adaptation?"
                    ),
                    "diagnosis": (
                        f"In {project_name}, how would you diagnose a LoRA training failure "
                        "by inspecting gradients and trainable parameters?"
                    ),
                    "validation": (
                        f"How would you test that the LoRA implementation actually changed "
                        f"Whisper predictions in {project_name}?"
                    ),
                }
        if objective.competency_id == "project.validation" and "bleu" in str(metrics).casefold():
            prompts["mechanism"] = (
                f"For {project_name}, explain what BLEU measures and what it cannot "
                "establish about speech translation quality?"
            )
    if project_name and not objective.competency_id.startswith("project."):
        # A role probe about a confirmed project must name that project without
        # asserting that the fallback's hypothetical incident actually happened.
        prompts = {
            method: f"For {project_name}, imagine this situation: {wording}"
            for method, wording in prompts.items()
        }
    # Stable criterion IDs preserve evaluator compatibility; descriptions are topic-specific.
    descriptions = (
        objective.topic.evidence,
        f"Justifies {objective.method} reasoning for {subject} and the stated scenario.",
        f"Provides observable evidence or an explicit validation method for {subject}.",
    )
    rubric = tuple(
        RubricCriterion(item.id, item.weight, description)
        for item, description in zip(reference.rubric, descriptions, strict=True)
    )
    return replace(
        reference,
        id=f"generated.{new_id()}",
        version="objectives.v1",
        primary_competency_id=objective.competency_id,
        secondary_competencies=(),
        question_family=objective.method,
        novelty_family=objective.evidence_family,
        difficulty=objective.difficulty,
        template=next(
            (
                wording
                for topic_id, wording in OPENINGS.values()
                if topic_id == objective.topic.id and objective.intent == "diagnostic_opening"
            ),
            prompts[objective.method],
        ),
        rubric=rubric,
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
    if (
        session.mode == "project_deep_dive"
        and len(asked) < 4
        and stop != "question_budget_exhausted"
    ):
        stop = None
    if _active_elapsed(session) >= session.time_budget_seconds:
        stop = "time_budget_exhausted"
    if stop:
        session.status = "completed"
        session.completed_at = now()
        session.stopping_reason = stop
        _stop_active_clock(session)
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
    if session.mode == "project_deep_dive" and not asked:
        preferred_competency_id = "project.architecture"
    history = _candidate_question_history(db, session)
    wording_history = list(history)
    previous_questions = [decrypt_text(item.encrypted_question) for item in wording_history]
    if session.learning_purpose == "learning_reassessment":
        from app.application.learning_context import studied_texts

        previous_questions.extend(studied_texts(db, session))
    from app.assessment.measurement import measurement_summary

    measurement = measurement_summary(
        [state.competency_id for state in states],
        asked,
        list(
            db.scalars(
                select(CompetencyEvidence).where(CompetencyEvidence.session_id == session.id)
            )
        ),
        compute_svd=False,
    )
    if get_settings().measurement_selector_mode == "shadow":
        from app.assessment.measurement import experimental_diagnostics, independent_observations

        basis = [state.competency_id for state in states]
        observations = independent_observations(
            basis,
            asked,
            list(
                db.scalars(
                    select(CompetencyEvidence).where(CompetencyEvidence.session_id == session.id)
                )
            ),
        )
        measurement["experimental"] = experimental_diagnostics(
            basis, observations, compute_svd=False
        )
    saved_blueprint = db.scalar(
        select(InterviewBlueprint).where(InterviewBlueprint.session_id == session.id)
    )
    blueprint_snapshot = (
        InterviewBlueprintOutput.model_validate_json(
            decrypt_text(saved_blueprint.encrypted_payload)
        )
        if saved_blueprint
        else None
    )
    planner_order = (
        InterviewBlueprintOutput.model_validate_json(
            decrypt_text(saved_blueprint.encrypted_payload)
        ).competency_ids
        if saved_blueprint and saved_blueprint.source == "model"
        else None
    )
    project_topic_ids = None
    if session.mode == "combined_adaptive":
        project_context = _project_context(db, session)
        if not project_context:
            raise HTTPException(
                status_code=409, detail="Confirm the selected project before continuing"
            )
        project_text = json.dumps(project_context).casefold()
        project_topic_ids = {
            topic.id
            for topics in topics_for_session(session.role_id).values()
            for topic in topics
            if any(
                re.search(r"(?<!\w)" + re.escape(alias.casefold()) + r"(?!\w)", project_text)
                for alias in topic.aliases
            )
        }
    rejected: dict[str, str] = {}
    open_conflict = db.scalar(
        select(EvidenceContradiction).where(
            EvidenceContradiction.session_id == session.id,
            EvidenceContradiction.status != "RESOLVED",
        )
    )
    if open_conflict is None and session.learning_topic_id and session.target_competency_ids:
        linked_conflicts = open_conflicts(db, session.id, session.target_competency_ids[0])
        open_conflict = linked_conflicts[0] if linked_conflicts else None
    if open_conflict is not None:
        preferred_competency_id = open_conflict.competency_id
        intent = "resolve_contradiction"
        target_difficulty = min(target_difficulty or 0.35, 0.40)
    # A transfer assessment must use its reviewed, unseen scenario. This scoped
    # policy avoids claiming semantic novelty from an unverified model rewrite.
    allow_hosted = hosted and session.learning_purpose != "learning_reassessment"
    original_generation_failure: str | None = None
    original_generation_validation: dict[str, object] | None = None
    from app.application.learning_context import prerequisites_met as learning_prerequisites_met

    prior_prerequisites = learning_prerequisites_met(db, session)
    target = (asked[-1].follow_up_signals or {}).get("criterion_target") if asked else None
    while True:
        objective, breakdown, exclusions = select_objective(
            session.role_id,
            states,
            history,
            session.selected_project_id,
            preferred_competency_id,
            intent,
            target_difficulty,
            session.policy,
            project_topic_ids,
            measurement,
            planner_order,
            reviewed_opening=session.mode == "adaptive_role" and not session.learning_purpose,
            context_anchors=anchor_payload(db, session),
            context_policy=blueprint_snapshot.context_policy if blueprint_snapshot else "incumbent",
            remaining_questions=session.question_budget - len(asked),
            required_topic_ids=set(
                cast(list[str], session.job_targeting.get("required_topic_ids", []))
            ),
            focused_competency_id=session.target_competency_ids[0]
            if (session.mode == "skill_gap_focus" or session.learning_purpose)
            and session.target_competency_ids
            else None,
            job_target_depths=cast(
                dict[str, object], session.job_targeting.get("target_depths", {})
            ),
            focused_topic_id=session.learning_topic_id,
            prior_prerequisites_met=prior_prerequisites,
            shadow_result={} if get_settings().measurement_selector_mode == "shadow" else None,
            criterion_method=str(target.get("method"))
            if get_settings().criterion_targeted_followups
            and isinstance(target, dict)
            and preferred_competency_id == asked[-1].primary_competency_id
            else "mechanism"
            if asked and asked[-1].status == "evaluated_without_evidence" and intent == "verify_gap"
            else None,
        )
        if objective is None:
            session.status = "completed"
            session.completed_at = now()
            session.stopping_reason = (
                "no_valid_fresh_question" if rejected else "no_fresh_assessment_objective"
            )
            _stop_active_clock(session)
            db.add(
                QuestionSelectionDecision(
                    session_id=session.id,
                    turn_sequence=sequence,
                    selected_question_id=None,
                    stopping_reason=session.stopping_reason,
                    exclusions={**exclusions, **rejected},
                )
            )
            return
        references = [
            item for item in questions if item.primary_competency_id == objective.competency_id
        ]
        if not references:
            raise HTTPException(status_code=409, detail="Assessment reference is unavailable")
        reference = min(references, key=lambda item: abs(item.difficulty - objective.difficulty))
        question = _objective_question(
            reference,
            objective,
            _project_name(db, session) if objective.project_ref else None,
            _project_context(db, session) if objective.project_ref else None,
            session.learning_purpose,
        )
        conflicts = open_conflicts(db, session.id, objective.competency_id)
        if conflicts and objective.intent == "resolve_contradiction":
            context = conflict_context(db, conflicts)[0]
            earlier = context["earlier_claim"][:110].replace("?", ".")
            later = context["later_claim"][:110].replace("?", ".")
            title = _project_name(db, session) if objective.project_ref else objective.topic.name
            diagnostic = {
                "normal_operation": (
                    "how would you reconcile these claims and verify the actual implementation"
                ),
                "changed_constraints": (
                    "how would a controlled test distinguish these conflicting explanations"
                ),
                "edge_case": (
                    "which incorrect input would expose the conflict, "
                    "and what resulting state would you inspect"
                ),
            }[objective.scenario]
            question = replace(
                question,
                template=(
                    f"For {title}, earlier you said '{earlier}', but later '{later}'; {diagnostic}?"
                ),
            )
        wording, source, prompt_hash, validation, fallback_reason = _dynamic_wording(
            db,
            session,
            question,
            objective.intent,
            objective.difficulty,
            asked,
            allow_hosted,
            objective,
            wording_history,
            previous_questions,
        )
        if allow_hosted and source != "dynamic":
            original_generation_failure = fallback_reason
            original_generation_validation = dict(validation)
        elif hosted and not allow_hosted and source != "dynamic":
            # Searching a different fallback objective does not mean consent was off.
            fallback_reason = (
                "reviewed_transfer_scenario"
                if session.learning_purpose == "learning_reassessment"
                else original_generation_failure or "question_validation_failed"
            )
        if validation["valid"]:
            if original_generation_validation:
                validation = {
                    **validation,
                    "original_generation": original_generation_validation,
                }
            exclusions.update(rejected)
            break
        # Search other valid fallback objectives without multiplying network waits.
        rejected[objective.signature] = "invalid_or_repeated_wording"
        history.append(InterviewTurn(session_id="rejected", question_signature=objective.signature))
        allow_hosted = False
    db.add(
        QuestionSelectionDecision(
            session_id=session.id,
            turn_sequence=sequence,
            selected_question_id=question.id,
            utility_score=breakdown.get("utility"),
            breakdown=breakdown,
            exclusions=exclusions,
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
            question_intent=objective.intent,
            difficulty=objective.difficulty,
            parent_turn_id=parent_turn_id,
            prompt_hash=prompt_hash,
            generation_validation=validation,
            fallback_reason=fallback_reason,
            encrypted_question=encrypt_text(wording),
            status="asked",
            reference_question_id=reference.id,
            assessment_objective={
                **objective.payload(),
                **(
                    {
                        "criterion_target": {
                            key: value
                            for key, value in target.items()
                            if key in {"version", "criterion_id", "method", "source_turn_id"}
                        }
                    }
                    if asked and (target := _criterion_followup_context(asked[-1], objective))
                    else {}
                ),
            },
            rubric_snapshot=TypeAdapter(QuestionDefinition).dump_python(
                replace(question, template=""), mode="json"
            ),
            question_signature=objective.signature,
        )
    )


def start_or_resume_interview(db: Session, user: User, session_id: str) -> dict[str, object]:
    session = _owned_session(db, user, session_id)
    if session.status == "completed":
        return _live_payload(db, session)
    hosted = _hosted_consent(db, user)
    if session.status == "ready":
        version = (
            db.get(ResumeVersion, session.resume_version_id) if session.resume_version_id else None
        )
        if session.resume_version_id and version is None:
            raise HTTPException(status_code=409, detail="Confirmed resume version is unavailable")
        redacted_text = decrypt_text(version.encrypted_redacted_text) if version else ""
        spans = _span_payload(db, version, redacted_text) if version else []
        db.flush()
        span_records = list(
            db.scalars(select(ResumeSpan).where(ResumeSpan.resume_version_id == version.id))
            if version
            else []
        )
        topic_definitions = topics_for_session(session.role_id)
        reviewed = (
            CandidateResume.model_validate_json(
                decrypt_bound(
                    version.encrypted_structure, f"resume:{user.id}:{version.id}:structure"
                )
            )
            if version and version.encrypted_structure
            else None
        )
        for state in db.scalars(
            select(SessionCompetencyState).where(SessionCompetencyState.session_id == session.id)
        ):
            state.familiarity = familiarity_for(
                topic_definitions.get(state.competency_id, ()), span_records, redacted_text
            )
            if reviewed and reviewed.revision > 0:
                # Once structured review is saved, only reviewed claims affect priority.
                confirmed = [item for item in reviewed.items if item.confirmed]
                signals: dict[str, object] = {}
                for topic in topic_definitions.get(state.competency_id, ()):
                    mentions = [
                        item
                        for item in confirmed
                        if any(
                            re.search(
                                r"(?<!\w)" + re.escape(alias) + r"(?!\w)", item.displayed_name, re.I
                            )
                            for alias in topic.aliases
                        )
                    ]
                    original_signal = state.familiarity.get(topic.id, {})
                    mention_status = (
                        original_signal.get("mention_status")
                        if isinstance(original_signal, dict)
                        else None
                    )
                    positive = bool(mentions) and (
                        mention_status not in {"NEGATED", "LIMITED_EXPOSURE"}
                        or any(item.source_type == "USER_CONFIRMED_ADDITION" for item in mentions)
                    )
                    signals[topic.id] = {
                        "mentioned_in_resume": positive,
                        "mention_count": len(mentions) if positive else 0,
                        "source_span_ids": list(
                            dict.fromkeys(
                                span_id
                                for item in mentions
                                if item.source_type == "RESUME_EXTRACTED"
                                for span_id in item.source_span_ids
                            )
                        ),
                        "familiarity_signal": float(positive),
                        "reviewed_additions": [
                            item.displayed_name
                            for item in mentions
                            if item.source_type == "USER_CONFIRMED_ADDITION"
                        ],
                    }
                state.familiarity = signals
        # Project extraction already uses the Profile Agent after resume
        # confirmation. Re-running it here blocks the first question without
        # improving live-question safety.
        profile, profile_source = (
            confirmed_profile(
                db,
                user,
                version,
                operation_id=db.scalar(
                    select(InterviewOperation.id).where(
                        InterviewOperation.session_id == session.id,
                        InterviewOperation.active_slot == 1,
                    )
                ),
            )
            if version
            else (CandidateProfileOutput(), "no_resume")
        )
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
        blueprint_source = "deterministic"
        if hosted and _hosted_consent(db, user):
            # Initial proposal only. Per-answer adaptation remains evidence-driven rules.
            bounded_profile = profile.model_copy(
                update={
                    "facts": [
                        fact.model_copy(update={"text": fact.text[:400]})
                        for fact in profile.facts[:20]
                    ],
                    "projects": [],
                }
            )
            result = plan_interview(
                owned_adapter(get_agent_adapter(), user.id, f"planner:{session.id}"),
                competency_ids,
                bounded_profile,
            )
            call = _record_agent_call(db, session, AgentRole.PLANNER, result)
            call.application_accepted, call.fallback_used = False, True
            if isinstance(result.payload, InterviewBlueprintOutput):
                approved = _validate_blueprint(result.payload, set(competency_ids))
                allowed_spans = {str(item["id"]) for item in spans}
                if approved and set(approved.project_probe_span_ids) <= allowed_spans:
                    blueprint, blueprint_source = approved, "model"
                    call.application_accepted, call.fallback_used = True, False
        blueprint.context_policy = get_settings().candidate_context_policy
        db.add(
            InterviewBlueprint(
                session_id=session.id,
                encrypted_payload=encrypt_text(blueprint.model_dump_json()),
                source=blueprint_source,
            )
        )
        session.started_at = now()
        session.active_started_at = None
        session.status = "active"
        # Reuse the initial profile/blueprint even if generation is interrupted.
        db.commit()
        _create_next_turn(db, session, hosted)
        if session.status == "active":
            session.active_started_at = now()
    elif session.status == "paused":
        session.status = "active"
        session.active_started_at = None
        if not db.scalar(
            select(InterviewTurn).where(
                InterviewTurn.session_id == session.id, InterviewTurn.status == "asked"
            )
        ):
            _create_next_turn(db, session, hosted)
    elif session.status == "active" and not db.scalar(
        select(InterviewTurn).where(
            InterviewTurn.session_id == session.id, InterviewTurn.status == "asked"
        )
    ):
        _create_next_turn(db, session, hosted)
        if session.status == "active":
            session.active_started_at = now()
    if session.status == "active" and session.active_started_at is None:
        session.active_started_at = now()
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
            owned_adapter(get_agent_adapter(), user.id, f"clarify:{turn.id}"),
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
    if turn.rubric_snapshot:
        return TypeAdapter(QuestionDefinition).validate_python(turn.rubric_snapshot)
    question = next(
        (item for item in _questions_for_session(session) if item.id == turn.question_id), None
    )
    if question is None:
        raise HTTPException(status_code=409, detail="Question catalog entry is unavailable")
    return question


def _valid_evaluation(
    evaluation: EvaluatorOutput, question: QuestionDefinition, answer: str
) -> bool:
    from pydantic import ValidationError

    try:
        EvaluatorOutput.model_validate(evaluation.model_dump())
    except ValidationError:
        return False
    expected = {item.id for item in question.rubric}
    received = {item.criterion_id for item in evaluation.criteria}
    if received != expected or len(evaluation.criteria) != len(expected):
        return False
    return (
        math.isfinite(evaluation.reliability)
        and 0 <= evaluation.reliability <= 1
        and all(
            (
                not item.quote
                and item.score is None
                and item.start_offset == item.end_offset == 0
                and not item.additional_evidence
            )
            or all(
                bool(span.quote.strip())
                and 0 <= span.start_offset < span.end_offset <= len(answer)
                and answer[span.start_offset : span.end_offset] == span.quote
                for span in [item, *item.additional_evidence]
            )
            for item in evaluation.criteria
        )
    )


_QUOTE_FOLDING = str.maketrans(
    {
        "‘": "'",
        "’": "'",
        "“": '"',
        "”": '"',
        "–": "-",
        "—": "-",
        "…": "...",
    }
)


def _fold_with_offsets(text: str) -> tuple[str, list[int]]:
    """Fold case, Unicode form, typographic quotes/dashes and whitespace runs, keeping a
    map from each folded character back to its index in the original text."""
    folded: list[str] = []
    origins: list[int] = []
    pending_space = True
    for position, char in enumerate(text):
        for piece in unicodedata.normalize("NFKC", char).translate(_QUOTE_FOLDING).casefold():
            if piece.isspace():
                if pending_space:
                    continue
                piece, pending_space = " ", True
            else:
                pending_space = False
            folded.append(piece)
            origins.append(position)
    return "".join(folded), origins


def _locate_quote(answer: str, quote: str) -> tuple[int, int] | None:
    """Find a model quote that differs from the answer only by whitespace, case or
    typographic characters. The span is returned only when it is unique, so the
    evidence is always an exact substring of the candidate's own answer."""
    haystack, origins = _fold_with_offsets(answer)
    needle = _fold_with_offsets(quote)[0].strip()
    if len(needle) < 3:
        return None
    start = haystack.find(needle)
    if start == -1 or haystack.find(needle, start + 1) != -1:
        return None
    return origins[start], origins[start + len(needle) - 1] + 1


def _normalize_evaluation(
    evaluation: EvaluatorOutput,
    question: QuestionDefinition,
    answer: str,
) -> EvaluatorOutput | None:
    from pydantic import ValidationError

    try:
        evaluation = EvaluatorOutput.model_validate(evaluation.model_dump())
    except ValidationError:
        return None
    expected = {criterion.id for criterion in question.rubric}
    if (
        not math.isfinite(evaluation.reliability)
        or not 0 <= evaluation.reliability <= 1
        or len(evaluation.criteria) != len(expected)
        or {item.criterion_id for item in evaluation.criteria} != expected
    ):
        return None
    normalized: list[CriterionEvaluation] = []
    for criterion in question.rubric:
        selected = next(item for item in evaluation.criteria if item.criterion_id == criterion.id)
        if not selected.quote and selected.score is None and not selected.additional_evidence:
            if selected.start_offset or selected.end_offset:
                return None
            normalized.append(selected)
            continue
        spans = []
        for span in [selected, *selected.additional_evidence]:
            if not span.quote.strip():
                return None
            text = span.quote
            if (
                0 <= span.start_offset < span.end_offset <= len(answer)
                and answer[span.start_offset : span.end_offset] == span.quote
            ):
                start = span.start_offset
            elif span.quote in answer:
                start = answer.find(span.quote)
                # Repair only a unique exact quote; never rewrite answer content.
                if answer.find(span.quote, start + 1) != -1:
                    return None
            else:
                # Models often normalise whitespace, case or quotation marks. Re-anchor
                # such a quote to the candidate's own exact text if that is unambiguous;
                # a paraphrase or invented quote is still rejected.
                located = _locate_quote(answer, span.quote)
                if located is None:
                    return None
                start, end = located
                text = answer[start:end]
            spans.append(
                AnswerEvidenceSpan(start_offset=start, end_offset=start + len(text), quote=text)
            )
        normalized.append(
            selected.model_copy(
                update={
                    "quote": spans[0].quote,
                    "start_offset": spans[0].start_offset,
                    "end_offset": spans[0].end_offset,
                    "additional_evidence": spans[1:],
                }
            )
        )

    from app.agents.contracts import DiagnosticReference

    diagnostics = []
    by_id = {item.criterion_id: item for item in normalized}
    for raw in evaluation.diagnostics:
        try:
            signal = DiagnosticReference.model_validate(raw)
        except ValidationError:
            continue
        evidence_criterion = by_id.get(signal.criterion_id)
        if (
            evidence_criterion is None
            or evidence_criterion.score is None
            or not 0 <= signal.start_offset < signal.end_offset <= len(answer)
            or answer[signal.start_offset : signal.end_offset] != signal.quote
            or not any(
                span.start_offset <= signal.start_offset < signal.end_offset <= span.end_offset
                and signal.quote in span.quote
                for span in [evidence_criterion, *evidence_criterion.additional_evidence]
            )
            or (signal.kind != "contradiction" and evidence_criterion.score > 0.5)
        ):
            continue
        diagnostics.append(signal.model_dump())
    return evaluation.model_copy(
        update={
            "criteria": normalized,
            "diagnostics": diagnostics,
            "detected_gaps": [],
            "possible_misconceptions": [],
            "contradiction_signals": [],
        }
    )


def _apply_evaluation(
    db: Session,
    session: AssessmentSession,
    turn: InterviewTurn,
    question: QuestionDefinition,
    evaluation: EvaluatorOutput,
    answer: str,
) -> float | None:
    from app.assessment.provenance import rubric_identity

    # Recheck the persisted authority before any score/evidence mutation.
    if (
        turn.session_id != session.id
        or turn.primary_competency_id != question.primary_competency_id
        or turn.question_id != question.id
        or turn.question_version != question.version
        or rubric_identity(_question_for_turn(session, turn)) != rubric_identity(question)
        or not _valid_evaluation(evaluation, question, answer)
        or not turn.encrypted_answer
        or decrypt_text(turn.encrypted_answer) != answer
    ):
        raise HTTPException(status_code=409, detail="Evaluation source identity is unavailable")
    if (
        any(isinstance(row, CompetencyEvidence) and row.turn_id == turn.id for row in db.new)
        or db.scalar(
            select(CompetencyEvidence.id).where(
                CompetencyEvidence.turn_id == turn.id, CompetencyEvidence.session_id == session.id
            )
        )
        or "criterion_observations" in turn.follow_up_signals
    ):
        raise HTTPException(status_code=409, detail="Evaluation evidence already applied")
    state = db.scalar(
        select(SessionCompetencyState).where(
            SessionCompetencyState.session_id == session.id,
            SessionCompetencyState.competency_id == question.primary_competency_id,
        )
    )
    if state is None:
        raise HTTPException(status_code=409, detail="Competency state is unavailable")
    # Existing encrypted metadata represents abstentions without fake zero-score
    # evidence rows. Only actual scored observations enter normalized evidence.
    turn.follow_up_signals = {
        **(turn.follow_up_signals or {}),
        "criterion_observations": {
            "version": "criterion-evidence.v2",
            "criteria": [
                {
                    "criterion_id": item.criterion_id,
                    "status": item.evidence_status,
                    "spans": [
                        [span.start_offset, span.end_offset]
                        for span in [item, *item.additional_evidence]
                        if span.quote
                    ],
                }
                for item in evaluation.criteria
            ],
        },
    }
    observed = [item for item in evaluation.criteria if item.score is not None]
    for item in observed:
        db.add(
            CompetencyEvidence(
                session_id=session.id,
                turn_id=turn.id,
                competency_id=state.competency_id,
                criterion_id=item.criterion_id,
                novelty_family=question.novelty_family,
                score=item.score,
                reliability=evaluation.reliability,
                start_offset=item.start_offset,
                end_offset=item.end_offset,
                encrypted_quote=encrypt_text(item.quote),
            )
        )
    rubric_weights = {item.id: item.weight for item in question.rubric}
    total_weight = sum(rubric_weights.values())
    observed_weight = sum(rubric_weights[item.criterion_id] for item in observed)
    coverage = observed_weight / total_weight if total_weight else 0.0
    if coverage < 0.60 or evaluation.reliability == 0:
        # Too little of the rubric was observed to move mastery. No zero is imputed;
        # the planner asks a bounded clarification instead.
        return None
    previous = list(
        db.scalars(
            select(CompetencyEvidence)
            .where(
                CompetencyEvidence.session_id == session.id,
                CompetencyEvidence.competency_id == state.competency_id,
                CompetencyEvidence.criterion_id == "aggregate",
            )
            .join(InterviewTurn, CompetencyEvidence.turn_id == InterviewTurn.id)
            .order_by(InterviewTurn.sequence, CompetencyEvidence.created_at, CompetencyEvidence.id)
        )
    )
    novelty_family = question.novelty_family
    # Reusing an answer/example under another intent or wording is dependent evidence.
    prior_turns = list(
        db.scalars(
            select(InterviewTurn)
            .where(
                InterviewTurn.session_id == session.id,
                InterviewTurn.primary_competency_id == state.competency_id,
                InterviewTurn.id != turn.id,
                InterviewTurn.encrypted_answer.is_not(None),
            )
            .order_by(InterviewTurn.sequence, InterviewTurn.id)
        )
    )
    for prior_turn in prior_turns:
        if prior_turn.encrypted_answer and repeats(
            answer, decrypt_text(prior_turn.encrypted_answer)
        ):
            prior_evidence = next(
                (item for item in previous if item.turn_id == prior_turn.id), None
            )
            if prior_evidence:
                novelty_family = prior_evidence.novelty_family
                break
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
    # Unobserved criteria are excluded, never scored as zero. Their absence lowers
    # confidence in proportion to the rubric weight left unobserved.
    score = (
        sum(cast(float, item.score) * rubric_weights[item.criterion_id] for item in observed)
        / observed_weight
    )
    reliability = evaluation.reliability * coverage
    for row in db.new:
        if isinstance(row, CompetencyEvidence) and row.turn_id == turn.id:
            row.novelty_family = novelty_family
    _update_competency_state(skill, state, score, reliability, question, novelty_family)
    first = observed[0]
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
    # Capability vectors do not authorize copying primary scores to secondary
    # competencies. Secondary updates require their own criterion contract;
    # that extension is deliberately not synthesized from this primary rubric.
    return score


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
            ("switch_dimension" if session.mode == "project_deep_dive" else "switch_competency")
            if turn.question_intent in {"verify_gap", "verify_claim"}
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
    del hosted
    approved = _deterministic_next_action(session, turn, evaluation, score)
    if (
        get_settings().criterion_targeted_followups
        and not evaluation.contradiction_signals
        and evaluation.reliability > 0
        and turn.question_intent not in {"verify_gap", "verify_claim"}
    ):
        from app.assessment.measurement import criterion_target

        question = _question_for_turn(session, turn)
        by_id = {
            item.criterion_id: item.score for item in evaluation.criteria if item.score is not None
        }
        target = criterion_target(
            question.version,
            [
                (item.id, by_id[item.id], item.description)
                for item in question.rubric
                if item.id in by_id
            ],
        )
        if target:
            turn.follow_up_signals = {
                **(turn.follow_up_signals or {}),
                "criterion_target": {**target, "source_turn_id": turn.id},
            }
            approved = approved.model_copy(
                update={
                    "action": "verify_gap",
                    "target_competency_id": turn.primary_competency_id,
                    "target_difficulty": turn.difficulty,
                    "reason_codes": ["criterion_targeted_followup"],
                }
            )
    db.add(
        PlannerAction(
            session_id=session.id,
            after_turn_id=turn.id,
            proposed_action=approved.action,
            approved_action=approved.action,
            target_competency_id=approved.target_competency_id,
            target_difficulty=approved.target_difficulty,
            reason_codes=approved.reason_codes,
            source="deterministic",
        )
    )
    return approved


def _evaluate_with_validation(
    db: Session,
    session: AssessmentSession,
    turn: InterviewTurn,
    question: QuestionDefinition,
    answer: str,
    rubric: str,
) -> EvaluatorOutput | None:
    adapter = owned_adapter(get_agent_adapter(), session.user_id, f"evaluate:{turn.id}")
    from app.application.learning_context import source_sessions

    eligible_sessions = source_sessions(db, session)
    conflicts = json.dumps(
        conflict_context(db, open_conflicts(db, session.id, turn.primary_competency_id))
    )
    prior_evidence = json.dumps(
        [
            {
                "evidence_id": item.id,
                "criterion_id": item.criterion_id,
                "quote": decrypt_text(item.encrypted_quote)[:400],
            }
            for item in db.scalars(
                select(CompetencyEvidence)
                .where(
                    CompetencyEvidence.session_id.in_(eligible_sessions),
                    CompetencyEvidence.competency_id == turn.primary_competency_id,
                    CompetencyEvidence.criterion_id != "aggregate",
                    CompetencyEvidence.turn_id != turn.id,
                    CompetencyEvidence.turn_id.in_(
                        select(InterviewTurn.id).where(
                            InterviewTurn.assessment_objective["subtopic_id"].as_string()
                            == session.learning_topic_id
                        )
                    )
                    if session.learning_topic_id
                    else true(),
                )
                .order_by(CompetencyEvidence.created_at.desc(), CompetencyEvidence.id)
                .limit(6)
            )
        ]
    )
    allowed_prior_ids = {item["evidence_id"] for item in json.loads(prior_evidence)}
    feedback = ""
    first_valid: EvaluatorOutput | None = None
    first_signals: dict[str, object] = {}
    with shared_deadline(deadline_seconds(AgentRole.EVALUATOR)):
        for attempt in range(2):
            if deadline_seconds(AgentRole.EVALUATOR) <= 0:
                break
            from app.application.consent import hosted_allowed

            if not hosted_allowed(db, session.user_id):
                break
            # End read/retry-accounting transactions before waiting on the provider.
            db.commit()
            result = evaluate_answer(
                adapter,
                decrypt_text(turn.encrypted_question),
                answer,
                rubric,
                conflicts,
                feedback,
                prior_evidence,
                json.dumps(
                    {
                        c: [{"id": t.id, "name": t.name} for t in topics]
                        for c, topics in topics_for_session(session.role_id).items()
                    }
                ),
            )
            call = _record_agent_call(db, session, AgentRole.EVALUATOR, result)
            call.application_accepted, call.fallback_used = False, True
            output = result.payload if isinstance(result.payload, EvaluatorOutput) else None
            normalized = _normalize_evaluation(output, question, answer) if output else None
            from app.assessment.provenance import diagnostics as provenance_diagnostics

            turn.follow_up_signals = {
                **(turn.follow_up_signals or {}),
                "criterion_provenance": provenance_diagnostics(
                    output,
                    normalized
                    if normalized and _valid_evaluation(normalized, question, answer)
                    else None,
                    question,
                    answer,
                    turn.id,
                ),
            }
            if normalized is None or not _valid_evaluation(normalized, question, answer):
                signals = turn.follow_up_signals
                provenance = signals["criterion_provenance"]
                assert isinstance(provenance, dict)
                provenance["failure_code"] = (
                    "evidence_validation_rejected" if output is not None else result.failure_code
                )
                turn.follow_up_signals = signals
            if normalized is not None and _valid_evaluation(normalized, question, answer):
                # Diagnostic explanations need the separately approved F02 encrypted
                # storage. References may be validated in memory, but are not persisted
                # or promoted into report facts in this phase.
                normalized.diagnostics = [
                    signal
                    for signal in normalized.diagnostics
                    if signal.get("kind") != "contradiction"
                    or (
                        isinstance(signal.get("earlier_evidence_id"), str)
                        and signal.get("earlier_evidence_id") in allowed_prior_ids
                        and (
                            earlier := db.get(CompetencyEvidence, signal.get("earlier_evidence_id"))
                        )
                        is not None
                        and earlier.session_id in eligible_sessions
                        and earlier.competency_id == turn.primary_competency_id
                        and earlier.criterion_id == signal.get("criterion_id")
                        and earlier.turn_id != turn.id
                    )
                ]
                # Coded conflict notice only; never persist the model's free-form
                # diagnosis in follow_up_signals. Existing conflict text stays encrypted.
                normalized.contradiction_signals = [
                    f"Evidence conflict for criterion {signal['criterion_id']}."
                    for signal in normalized.diagnostics
                    if signal.get("kind") == "contradiction"
                ]
                call.application_accepted, call.fallback_used = True, False
                if first_valid is not None:
                    # Second look: adopt it only if it observed strictly more of the rubric.
                    if _observed_coverage(normalized, question) > _observed_coverage(
                        first_valid, question
                    ):
                        return normalized
                    call.application_accepted, call.fallback_used = False, True
                    call.failure_code = "second_look_not_better"
                    turn.follow_up_signals = first_signals
                    return first_valid
                if (
                    not attempt
                    and _needs_second_look(normalized, question, answer)
                    and deadline_seconds(AgentRole.EVALUATOR) >= 6
                ):
                    first_valid, first_signals = normalized, dict(turn.follow_up_signals or {})
                    missing = [
                        item.criterion_id for item in normalized.criteria if item.score is None
                    ]
                    feedback = (
                        f"Second look: criteria {', '.join(missing)} were marked unobserved or "
                        "ambiguous. Re-read the answer. If it addresses a criterion even briefly "
                        "or implicitly, score it with an exact quote. Keep a criterion unobserved "
                        "only when the answer truly never touches it; never guess."
                    )
                    continue
                return normalized
            if output is None:
                if result.failure_code == "invalid_output" and not attempt:
                    # Truncated or malformed JSON: one more bounded attempt, never a score.
                    feedback = (
                        "Previous output was incomplete or not valid JSON. Return one compact, "
                        "complete JSON object with every supplied criterion; keep each quote "
                        "short and exact."
                    )
                    continue
                break
            if result.request_count > 1 or attempt:
                call.failure_code = "evidence_validation_rejected"
                break
            call.failure_code = "evidence_validation_rejected"
            feedback = (
                "Previous output failed evidence validation: return each supplied criterion "
                "exactly once, no extra criteria. Scored observations need verbatim current-answer "
                "quotes and exact offsets. Use unobserved/ambiguous with score null for absent "
                "or insufficient evidence; never fabricate a quote or silently replace an invalid "
                "quote with abstention. Do not change scores merely to pass validation."
            )
    if first_valid is not None:
        turn.follow_up_signals = first_signals
        return first_valid
    return None


def _observed_coverage(evaluation: EvaluatorOutput, question: QuestionDefinition) -> float:
    weights = {item.id: item.weight for item in question.rubric}
    total = sum(weights.values())
    observed = sum(
        weights.get(item.criterion_id, 0.0)
        for item in evaluation.criteria
        if item.score is not None
    )
    return observed / total if total else 0.0


def _needs_second_look(
    evaluation: EvaluatorOutput, question: QuestionDefinition, answer: str
) -> bool:
    """A substantive answer that left most of the rubric unobserved deserves one re-read."""
    return len(answer.split()) >= 40 and _observed_coverage(evaluation, question) < 0.60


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
        if decrypt_text(previous_submission.encrypted_answer or "") != answer:
            raise HTTPException(status_code=409, detail="Submission key belongs to another answer")
        if session.status == "completed" or db.scalar(
            select(InterviewTurn.id).where(
                InterviewTurn.session_id == session.id,
                InterviewTurn.sequence > previous_submission.sequence,
            )
        ):
            return _live_payload(db, session)
    if session.status != "active":
        raise HTTPException(status_code=409, detail="Interview is not active")
    turn = previous_submission or db.scalar(
        select(InterviewTurn)
        .where(InterviewTurn.session_id == session.id, InterviewTurn.status == "asked")
        .order_by(InterviewTurn.sequence.desc())
    )
    if turn is None:
        raise HTTPException(status_code=409, detail="No question is waiting for an answer")
    question = _question_for_turn(session, turn)
    hosted = _hosted_consent(db, user)
    turn.encrypted_answer = encrypt_text(answer)
    turn.idempotency_key = idempotency_key
    turn.answered_at = now()
    _stop_active_clock(session)
    if previous_submission is None:
        turn.status = "answered"
    # The transcript survives provider failures or a server restart.
    db.commit()
    next_action: PlannerActionOutput | None = None
    evaluation_output: EvaluatorOutput | None = None
    if turn.status in {"evaluated", "evaluated_without_evidence"}:
        action = db.scalar(select(PlannerAction).where(PlannerAction.after_turn_id == turn.id))
        if action:
            next_action = PlannerActionOutput.model_validate(
                {
                    "action": action.approved_action,
                    "target_competency_id": action.target_competency_id,
                    "target_difficulty": action.target_difficulty,
                    "reason_codes": action.reason_codes,
                }
            )
    elif hosted:
        rubric = json.dumps(
            [{"id": item.id, "description": item.description} for item in question.rubric]
        )
        evaluation_output = _evaluate_with_validation(db, session, turn, question, answer, rubric)
        if evaluation_output is not None:
            operation = db.scalar(
                select(InterviewOperation).where(
                    InterviewOperation.session_id == session.id,
                    InterviewOperation.active_slot == 1,
                )
            )
            if operation:
                operation.status = "updating"
                db.commit()
            score = _apply_evaluation(db, session, turn, question, evaluation_output, answer)
            turn.follow_up_signals = {
                **(turn.follow_up_signals or {}),
                "answer_completeness": evaluation_output.answer_completeness,
            }
            if score is not None:
                reconcile_evidence(db, turn, evaluation_output, answer)
                next_action = _plan_after_answer(
                    db, session, turn, evaluation_output, score, hosted
                )
                turn.status = "evaluated"
            else:
                turn.status = "evaluated_without_evidence"
        else:
            turn.status = "evaluated_without_evidence"
    else:
        turn.status = "evaluated_without_evidence"
    if next_action is None and turn.status == "evaluated_without_evidence":
        # Unavailable evaluation is not a low score. Request one clarification,
        # subject to the selector's existing coverage/follow-up/budget guards.
        action_name: Literal["switch_competency", "verify_gap"] = (
            "switch_competency" if turn.question_intent == "verify_gap" else "verify_gap"
        )
        evidence_reason = (
            "evaluation_incomplete"
            if turn.follow_up_signals.get("criterion_observations")
            else "evaluation_unavailable"
        )
        next_action = PlannerActionOutput(
            action=action_name,
            target_competency_id=turn.primary_competency_id,
            target_difficulty=min(turn.difficulty, 0.35),
            reason_codes=[
                f"{evidence_reason}_clarification"
                if action_name == "verify_gap"
                else f"{evidence_reason}_followup_limit"
            ],
        )
        db.add(
            PlannerAction(
                session_id=session.id,
                after_turn_id=turn.id,
                proposed_action=next_action.action,
                approved_action=next_action.action,
                target_competency_id=next_action.target_competency_id,
                target_difficulty=next_action.target_difficulty,
                reason_codes=next_action.reason_codes,
                source="deterministic",
            )
        )
    if get_settings().assessment_shadow_mode == "shadow":
        from app.assessment.shadow import Observation, assess

        db.flush()
        accepted_rows = list(
            db.scalars(
                select(CompetencyEvidence)
                .join(InterviewTurn, CompetencyEvidence.turn_id == InterviewTurn.id)
                .where(
                    CompetencyEvidence.session_id == session.id,
                    InterviewTurn.session_id == session.id,
                    CompetencyEvidence.competency_id == turn.primary_competency_id,
                    InterviewTurn.primary_competency_id == turn.primary_competency_id,
                    CompetencyEvidence.criterion_id == "aggregate",
                )
            )
        )
        turn.follow_up_signals = {
            **(turn.follow_up_signals or {}),
            "assessment_shadow": assess(
                [
                    Observation(row.novelty_family, row.score, row.reliability)
                    for row in accepted_rows
                ],
                unavailable=turn.status == "evaluated_without_evidence",
                recorded_conflict=bool(open_conflicts(db, session.id, turn.primary_competency_id)),
            ),
        }
    from app.infrastructure.models import TranscriptionResult

    for cached in db.scalars(
        select(TranscriptionResult)
        .join(InterviewOperation, InterviewOperation.id == TranscriptionResult.operation_id)
        .where(InterviewOperation.turn_id == turn.id)
    ):
        cached.encrypted_payload = None
    register_topics(db, session, turn, answer, evaluation_output)
    # The next request must see the evidence just validated for this answer.
    db.commit()
    operation = db.scalar(
        select(InterviewOperation).where(
            InterviewOperation.session_id == session.id,
            InterviewOperation.active_slot == 1,
            InterviewOperation.kind == "answer",
        )
    )
    if operation:
        operation.status = "generating"
        db.commit()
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
    if session.status == "active":
        session.active_started_at = now()
    db.commit()
    db.refresh(session)
    return _live_payload(db, session)


def pause_interview(db: Session, user: User, session_id: str) -> dict[str, object]:
    session = _owned_session(db, user, session_id)
    if session.status != "active":
        raise HTTPException(status_code=409, detail="Only an active interview can be paused")
    if not db.scalar(
        select(InterviewTurn.id).where(
            InterviewTurn.session_id == session_id, InterviewTurn.status == "asked"
        )
    ):
        raise HTTPException(status_code=409, detail="Retry interrupted processing before pausing")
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
