"""Offline evidence-boundary regressions; assigned scores are not expert labels."""

import pytest
from app.agents.contracts import CriterionEvaluation, EvaluatorOutput
from app.application.interviews import _deterministic_next_action, _normalize_evaluation
from app.assessment.questions import get_questions
from app.evals.stage8a import cases, evaluation
from app.infrastructure.models import AssessmentSession, InterviewTurn
from pydantic import ValidationError


@pytest.mark.parametrize("zero_length", [False, True])
def test_unique_quote_repair_preserves_scores_and_reliability(zero_length):
    question = get_questions("backend-engineer")[0]
    answer = "Before the change. I have not tested restart recovery."
    quote = "I have not tested restart recovery."
    raw = EvaluatorOutput(
        criteria=[
            CriterionEvaluation(
                criterion_id=c.id,
                score=0.9,
                start_offset=1,
                end_offset=1 if zero_length else 2,
                quote=quote,
            )
            for c in question.rubric
        ],
        reliability=1,
    )
    before = raw.model_dump()
    fixed = _normalize_evaluation(raw, question, answer)
    assert fixed is not None
    assert all(answer[c.start_offset : c.end_offset] == quote for c in fixed.criteria)
    assert all(c.score == 0.9 for c in fixed.criteria) and fixed.reliability == 1
    assert raw.model_dump() == before
    # Structurally valid quotes do not justify high verification scores by themselves.


@pytest.mark.parametrize("occurrence", [0, 1])
def test_exact_repeated_quote_keeps_its_original_negation_context(occurrence):
    question = get_questions("backend-engineer")[0]
    answer = "I did not test restart. Later I did test restart."
    quote = "test restart"
    start = answer.find(quote) if occurrence == 0 else answer.rfind(quote)
    raw = evaluation(question, answer, [0.5] * len(question.rubric))
    for ref in raw.criteria:
        ref.quote, ref.start_offset, ref.end_offset = quote, start, start + len(quote)
    fixed = _normalize_evaluation(raw, question, answer)
    assert fixed and all(c.start_offset == start for c in fixed.criteria)


@pytest.mark.parametrize(
    "answer,quote",
    [
        ("I did not test restart. Later I did test restart.", "test restart"),
        ("aaa", "aa"),  # Overlapping occurrences are ambiguous too.
    ],
)
def test_ambiguous_zero_length_repair_rejected(answer, quote):
    question = get_questions("backend-engineer")[0]
    raw = evaluation(question, answer, [0.5] * len(question.rubric))
    for ref in raw.criteria:
        ref.quote, ref.start_offset, ref.end_offset = quote, 0, 0
    assert _normalize_evaluation(raw, question, answer) is None


def test_wrong_criterion_and_reused_quote_are_structurally_accepted_not_semantically_proven():
    case = cases()[0]
    from app.assessment.questions import QuestionDefinition
    from pydantic import TypeAdapter

    question = TypeAdapter(QuestionDefinition).validate_python(case["question"])
    quote = case["answer"].split(". ")[0] + "."
    raw = evaluation(question, case["answer"], [1] * len(question.rubric))
    for ref in raw.criteria:
        ref.quote, ref.start_offset, ref.end_offset = quote, 0, len(quote)
    fixed = _normalize_evaluation(raw, question, case["answer"])
    assert fixed and len({c.quote for c in fixed.criteria}) == 1
    # The mechanism-only excerpt is accepted for verification too. No entailment is checked.


def test_empty_criterion_quote_and_missing_reliability_are_rejected():
    question = get_questions("backend-engineer")[0]
    raw = evaluation(question, "A response", [0.5] * len(question.rubric))
    raw.criteria[0].quote = ""
    normalized = _normalize_evaluation(raw, question, "A response")
    # The empty-quote criterion abstains (no score); it can never count as evidence.
    assert normalized is not None
    assert normalized.criteria[0].score is None
    assert normalized.criteria[0].evidence_status == "ambiguous"
    with pytest.raises(ValidationError):
        EvaluatorOutput.model_validate({"criteria": []})


@pytest.mark.parametrize("reliability", [0.5, 0.7, 0.75, 1.0])
def test_reported_reliability_is_an_effective_update_weight_not_a_calibration_test(reliability):
    from app.assessment.skill_state import SkillState

    skill = SkillState(competency_id="synthetic", importance=1)
    skill.apply_evidence(1, reliability, "independent")
    assert skill.mastery == pytest.approx(0.5 + 0.15 * reliability)
    assert skill.uncertainty == pytest.approx(1 - 0.5 * reliability)
    # This is a deterministic formula check, never a correctness-probability estimate.


@pytest.mark.parametrize(
    "field,value",
    [
        ("reliability", -0.01),
        ("reliability", 1.01),
        ("answer_completeness", -0.01),
        ("answer_completeness", 1.01),
    ],
)
def test_metadata_bounds(field, value):
    with pytest.raises(ValidationError):
        EvaluatorOutput.model_validate({"criteria": [], "reliability": 0.5, field: value})


@pytest.mark.parametrize("value", [-0.01, 1.01])
def test_criterion_score_bounds(value):
    with pytest.raises(ValidationError):
        CriterionEvaluation(
            criterion_id="concept", score=value, start_offset=0, end_offset=1, quote="x"
        )


def test_default_completeness_is_neutral_at_strict_followup_threshold():
    session = AssessmentSession(mode="role_interview")
    turn = InterviewTurn(
        primary_competency_id="backend.api-design",
        difficulty=0.55,
        question_intent="switch_competency",
    )
    output = EvaluatorOutput(criteria=[], reliability=0.9)
    assert output.answer_completeness == 0.5
    assert _deterministic_next_action(session, turn, output, 0.8).action == "increase_difficulty"
    output.answer_completeness = 0.49
    assert _deterministic_next_action(session, turn, output, 0.8).action == "verify_gap"
