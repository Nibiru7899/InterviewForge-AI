"""Controlled capability evaluation for InterviewForge.

This is intentionally not a model-quality or user-study benchmark.  It runs
repeatable, known scenarios against the deterministic safety and adaptation
rules so a presentation can report what the implemented system demonstrably
does today.
"""

from dataclasses import dataclass

from app.agents.contracts import EvaluatorOutput
from app.application.interviews import (
    _deterministic_next_action,
    _fallback_question,
    _question_validation,
)
from app.assessment.project_dimensions import PROJECT_QUESTIONS
from app.assessment.skill_state import SkillState
from app.infrastructure.models import AssessmentSession, InterviewTurn

PROJECT: dict[str, object] = {
    "name": "Atlas",
    "description": "A FastAPI service that stores workflow data in PostgreSQL.",
    "technologies": ["FastAPI", "PostgreSQL"],
    "contribution": "Implemented API boundaries and persistence.",
    "architecture": "FastAPI API connected to PostgreSQL.",
}


@dataclass(frozen=True)
class CapabilityResult:
    name: str
    passed: int
    total: int
    note: str

    @property
    def percentage(self) -> float:
        return round(100 * self.passed / self.total, 1) if self.total else 0.0

    def as_dict(self) -> dict[str, object]:
        return {
            "name": self.name,
            "passed": self.passed,
            "total": self.total,
            "percentage": self.percentage,
            "note": self.note,
        }


def _evaluation(*, completeness: float = 0.8, contradiction: bool = False) -> EvaluatorOutput:
    return EvaluatorOutput(
        criteria=[],
        reliability=0.8,
        answer_completeness=completeness,
        contradiction_signals=["conflicts with earlier evidence"] if contradiction else [],
    )


def evaluate_adaptive_decisions() -> CapabilityResult:
    role_session = AssessmentSession(mode="adaptive_role")
    project_session = AssessmentSession(mode="project_deep_dive")
    role_turn = InterviewTurn(primary_competency_id="backend.api-design", difficulty=0.6)
    project_first = InterviewTurn(primary_competency_id="project.architecture", difficulty=0.55)
    project_follow_up = InterviewTurn(
        primary_competency_id="project.architecture", difficulty=0.7, parent_turn_id="turn-1"
    )
    scenarios: tuple[tuple[AssessmentSession, InterviewTurn, EvaluatorOutput, float, str], ...] = (
        (role_session, role_turn, _evaluation(), 0.85, "increase_difficulty"),
        (role_session, role_turn, _evaluation(completeness=0.3), 0.30, "verify_gap"),
        (role_session, role_turn, _evaluation(contradiction=True), 0.70, "resolve_contradiction"),
        (project_session, project_first, _evaluation(), 0.70, "project_probe"),
        (project_session, project_follow_up, _evaluation(), 0.70, "switch_dimension"),
    )
    passed = sum(
        _deterministic_next_action(session, turn, evaluation, score).action == expected
        for session, turn, evaluation, score, expected in scenarios
    )
    return CapabilityResult(
        "Adaptive decision conformance",
        passed,
        len(scenarios),
        "Strong, weak, contradictory, and project follow-up scenarios select the expected action.",
    )


def evaluate_question_safety() -> CapabilityResult:
    previous = ["In Atlas, how did FastAPI shape your API boundary?"]
    scenarios: tuple[tuple[str, list[str], bool], ...] = (
        ("In Atlas, how did PostgreSQL influence your data consistency design?", [], True),
        ("How did FastAPI affect Atlas API boundaries?", [], True),
        (previous[0], previous, False),
        ("How did Kubernetes affect Atlas deployment?", [], False),
        ("What rubric score do you expect for Atlas?", [], False),
        ("How did Atlas work? Why did it work?", [], False),
        ("Atlas?", [], False),
        ("For Atlas, what FastAPI implementation choice did you personally own?", [], True),
    )
    passed = sum(
        _question_validation(wording, history, PROJECT)[0] is expected
        for wording, history, expected in scenarios
    )
    return CapabilityResult(
        "Question safety and grounding",
        passed,
        len(scenarios),
        (
            "Rejects repeated, ungrounded, multi-question, too-short, and "
            "assessment-revealing wording."
        ),
    )


def evaluate_fallback_novelty() -> CapabilityResult:
    generated: list[str] = []
    valid = 0
    for question in PROJECT_QUESTIONS:
        history: list[str] = []
        for _ in range(3):
            wording, _ = _fallback_question(
                question,
                "increase_difficulty",
                PROJECT,
                history,
                "I implemented the API boundary and verified the workflow with tests.",
            )
            is_valid, _ = _question_validation(wording, history, PROJECT)
            if is_valid and wording not in history:
                valid += 1
            history.append(wording)
            generated.append(wording)
    return CapabilityResult(
        "Fallback novelty and project grounding",
        valid,
        len(generated),
        "Generates three distinct, validated fallback questions for each project dimension.",
    )


def evaluate_evidence_independence() -> CapabilityResult:
    independent = SkillState(competency_id="backend.api-design", importance=1.0)
    repeated = SkillState(competency_id="backend.api-design", importance=1.0)
    independent.apply_evidence(0.9, 0.9, "design")
    independent.apply_evidence(0.9, 0.9, "debugging")
    repeated.apply_evidence(0.9, 0.9, "design")
    repeated.apply_evidence(0.9, 0.9, "design")
    conditions = (
        independent.independent_evidence_count == 2,
        repeated.independent_evidence_count == 1,
        independent.uncertainty < repeated.uncertainty,
    )
    return CapabilityResult(
        "Independent evidence handling",
        sum(conditions),
        len(conditions),
        "Independent evidence reduces uncertainty more than repeated evidence from one family.",
    )


def run_capability_evaluation() -> list[dict[str, object]]:
    return [
        result.as_dict()
        for result in (
            evaluate_adaptive_decisions(),
            evaluate_question_safety(),
            evaluate_fallback_novelty(),
            evaluate_evidence_independence(),
        )
    ]
