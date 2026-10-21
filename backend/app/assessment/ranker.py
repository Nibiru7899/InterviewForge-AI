from dataclasses import dataclass

from app.assessment.policies import InterviewPolicy
from app.assessment.questions import QuestionDefinition, difficulty_fit
from app.infrastructure.models import SessionCompetencyState


@dataclass(frozen=True)
class Selection:
    question: QuestionDefinition | None
    utility: float | None
    breakdown: dict[str, float]
    exclusions: dict[str, str]
    stopping_reason: str | None = None


def _ineligibility(
    question: QuestionDefinition,
    asked_ids: set[str],
    state_by_competency: dict[str, SessionCompetencyState],
) -> str | None:
    if question.id in asked_ids:
        return "already_asked"
    if question.question_family == "foundation":
        return None
    unmet = [
        item
        for item in question.prerequisites
        if not state_by_competency.get(item)
        or not state_by_competency[item].evidence_count
        or (state_by_competency[item].mastery or 0) < 0.60
        or (state_by_competency[item].uncertainty or 0) > 0.65
    ]
    return f"unmet_prerequisites:{','.join(unmet)}" if unmet else None


def select_question(
    policy: InterviewPolicy,
    questions: tuple[QuestionDefinition, ...],
    states: list[SessionCompetencyState],
    asked_ids: set[str],
    relevant_competencies: set[str] | None = None,
) -> Selection:
    state_by_competency = {state.competency_id: state for state in states}
    exclusions = {
        question.id: reason
        for question in questions
        if (reason := _ineligibility(question, asked_ids, state_by_competency)) is not None
    }
    candidates = [question for question in questions if question.id not in exclusions]
    if not candidates:
        return Selection(None, None, {}, exclusions, "no_eligible_questions")
    if policy is InterviewPolicy.FIXED:
        question = sorted(candidates, key=lambda item: item.id)[0]
        return Selection(question, 0.0, {"fixed_sequence": 1.0}, exclusions)
    if policy is InterviewPolicy.LEGACY_HEURISTIC:

        def heuristic_key(question: QuestionDefinition) -> tuple[float, float, str]:
            state = state_by_competency[question.primary_competency_id]
            mastery = state.mastery if state.mastery is not None else 0.5
            target = 0.82 if mastery >= 0.70 else 0.60 if mastery >= 0.40 else 0.30
            return (abs(question.difficulty - target), -state.role_importance, question.id)

        question = sorted(candidates, key=heuristic_key)[0]
        return Selection(question, 0.0, {"documented_heuristic_baseline": 1.0}, exclusions)

    scored: list[Selection] = []
    for question in candidates:
        state = state_by_competency[question.primary_competency_id]
        evidence_count = state.evidence_count or 0
        independent_count = state.independent_evidence_count or 0
        mastery = state.mastery if state.mastery is not None else 0.5
        uncertainty = state.uncertainty if state.uncertainty is not None else 1.0
        coverage = 1.0 if evidence_count == 0 else 0.35 if not state.completed else 0.0
        novelty = 1.0 if independent_count < 2 else 0.2
        fit = difficulty_fit(mastery, question.difficulty)
        repetition = 1.0 if evidence_count else 0.0
        time_penalty = question.estimated_seconds / 300.0
        breakdown = {
            "importance_uncertainty": 0.25 * state.role_importance * uncertainty,
            "coverage": 0.18 * coverage,
            "information_value": 0.15 * question.information_value,
            "discrimination": 0.12 * question.discrimination,
            "difficulty_fit": 0.10 * fit,
            "novelty": 0.08 * novelty,
            "resume_relevance": 0.05
            if question.primary_competency_id in (relevant_competencies or set())
            else 0.0,
            "repetition_penalty": -0.04 * repetition,
            "time_penalty": -0.03 * time_penalty,
        }
        scored.append(Selection(question, sum(breakdown.values()), breakdown, exclusions))
    return max(
        scored, key=lambda item: (item.utility or 0.0, item.question.id if item.question else "")
    )


def stopping_reason(
    states: list[SessionCompetencyState], asked_count: int, question_budget: int
) -> str | None:
    if asked_count >= question_budget:
        return "question_budget_exhausted"
    critical = [state for state in states if state.role_importance >= 0.85]
    if critical and all(
        state.independent_evidence_count >= 2
        and state.uncertainty <= 0.25
        and state.contradiction_count == 0
        for state in critical
    ):
        return "critical_competencies_sufficiently_assessed"
    return None
