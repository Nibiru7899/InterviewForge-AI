from app.agents.contracts import CriterionEvaluation, EvaluatorOutput
from app.application.interviews import (
    _deterministic_next_action,
    _fallback_question,
    _generation_message,
    _normalize_evaluation,
    _normalize_generated_question,
    _question_validation,
)
from app.assessment.project_dimensions import PROJECT_QUESTIONS
from app.infrastructure.models import AssessmentSession, InterviewTurn


def test_historical_reference_question_does_not_claim_current_ai_is_disabled():
    assert (
        _generation_message("hosted_disabled", True)
        == "Using offline interview mode for this question."
    )
    assert (
        _generation_message("hosted_disabled", False)
        == "Using offline interview mode for this question."
    )
    assert (
        _generation_message("does_not_test_selected_subtopic", True)
        == "The AI question failed validation. This is a saved offline question, "
        "not a validated AI follow-up."
    )


def _evaluation(score: float, *, completeness: float = 0.8, contradiction: bool = False):
    return EvaluatorOutput(
        criteria=[],
        reliability=0.8,
        answer_completeness=completeness,
        contradiction_signals=["conflicts with earlier evidence"] if contradiction else [],
    ), score


def test_dynamic_question_validation_rejects_duplicates_and_ungrounded_projects() -> None:
    valid, reasons = _question_validation(
        "In Atlas, how did FastAPI affect your API boundary decisions?",
        [],
        {"name": "Atlas", "technologies": ["FastAPI"]},
    )
    assert valid and not reasons
    valid, reasons = _question_validation(
        "In Atlas, how did FastAPI affect your API boundary decisions?",
        ["In Atlas, how did FastAPI affect your API boundary decisions?"],
        {"name": "Atlas", "technologies": ["FastAPI"]},
    )
    assert not valid and "repeats_previous_question" in reasons
    valid, reasons = _question_validation(
        "How did Kubernetes affect your deployment?",
        [],
        {"name": "Atlas", "technologies": ["FastAPI"]},
    )
    assert not valid and "unsupported_project_grounding" in reasons


def test_generated_question_normalization_removes_wrappers_and_bad_character() -> None:
    assert (
        _normalize_generated_question("**Question: How did Atlas \ufffd fail?**")
        == "How did Atlas — fail?"
    )


def test_confirmed_hyphenated_project_name_is_not_an_invented_claim():
    project = {"name": "Telugu-to-English Speech-to-Speech Pipeline", "technologies": ["Python"]}
    valid, reasons = _question_validation(
        "In Telugu-to-English Speech-to-Speech Pipeline, how did you implement the Python flow?",
        [],
        project,
    )
    assert valid and not reasons
    valid, reasons = _question_validation(
        "In Telugu-to-English Speech-to-Speech Pipeline, how did Kubernetes handle failures?",
        [],
        project,
    )
    assert not valid and "unsupported_project_claim" in reasons


def test_evaluator_duplicates_are_rejected_and_unique_offsets_are_repaired() -> None:
    answer = "I built the API, chose PostgreSQL for transactions, and verified it with tests."
    evaluation = EvaluatorOutput(
        criteria=[
            CriterionEvaluation(
                criterion_id="specificity",
                score=0.4,
                start_offset=99,
                end_offset=1,
                quote="built the API",
            ),
            CriterionEvaluation(
                criterion_id="specificity",
                score=0.8,
                start_offset=0,
                end_offset=0,
                quote="chose PostgreSQL for transactions",
            ),
            CriterionEvaluation(
                criterion_id="reasoning",
                score=0.75,
                start_offset=0,
                end_offset=0,
                quote="PostgreSQL for transactions",
            ),
            CriterionEvaluation(
                criterion_id="verification",
                score=0.9,
                start_offset=0,
                end_offset=0,
                quote="verified it with tests",
            ),
        ],
        reliability=0.9,
    )
    repaired = _normalize_evaluation(evaluation, PROJECT_QUESTIONS[0], answer)
    assert repaired is None  # Do not cherry-pick the higher duplicate score.
    evaluation.criteria = evaluation.criteria[1:]
    repaired = _normalize_evaluation(evaluation, PROJECT_QUESTIONS[0], answer)
    assert repaired is not None
    assert [item.criterion_id for item in repaired.criteria] == [
        "specificity",
        "reasoning",
        "verification",
    ]
    assert repaired.criteria[0].quote == "chose PostgreSQL for transactions"
    assert all(
        answer[item.start_offset : item.end_offset] == item.quote for item in repaired.criteria
    )


def test_evidence_signals_drive_next_action_and_difficulty() -> None:
    session = AssessmentSession(mode="adaptive_role")
    turn = InterviewTurn(primary_competency_id="backend.api-design", difficulty=0.6)
    evaluation, score = _evaluation(0.85)
    strong = _deterministic_next_action(session, turn, evaluation, score)
    assert strong.action == "increase_difficulty"
    assert strong.target_difficulty > turn.difficulty

    evaluation, score = _evaluation(0.3, completeness=0.3)
    weak = _deterministic_next_action(session, turn, evaluation, score)
    assert weak.action == "verify_gap"
    assert weak.target_difficulty < turn.difficulty

    evaluation, score = _evaluation(0.7, contradiction=True)
    conflict = _deterministic_next_action(session, turn, evaluation, score)
    assert conflict.action == "resolve_contradiction"


def test_project_actions_deepen_once_then_switch_dimensions() -> None:
    session = AssessmentSession(mode="project_deep_dive")
    first = InterviewTurn(
        primary_competency_id="project.architecture", difficulty=0.55, parent_turn_id=None
    )
    evaluation, score = _evaluation(0.85)
    deepen = _deterministic_next_action(session, first, evaluation, score)
    assert deepen.action == "increase_difficulty"

    follow_up = InterviewTurn(
        primary_competency_id="project.architecture",
        difficulty=0.70,
        parent_turn_id="turn-1",
    )
    switch = _deterministic_next_action(session, follow_up, evaluation, score)
    assert switch.action == "switch_dimension"


def test_project_fallback_changes_wording_and_uses_answer_context() -> None:
    project = {"name": "Atlas", "technologies": ["FastAPI", "PostgreSQL"]}
    question = next(
        item for item in PROJECT_QUESTIONS if item.primary_competency_id == "project.architecture"
    )
    first, _ = _fallback_question(question, "switch_dimension", project, [], "")
    second, _ = _fallback_question(
        question,
        "increase_difficulty",
        project,
        [first],
        "Requests pass through FastAPI before PostgreSQL.",
    )
    third, _ = _fallback_question(
        question,
        "verify_gap",
        project,
        [first, second],
        "I am not sure which boundary I owned.",
    )

    assert len({first, second, third}) == 3
    assert all("Atlas" in item for item in (first, second, third))
    assert "evidence unclear" in third
