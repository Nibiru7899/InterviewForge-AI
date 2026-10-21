"""Stage 8A authored offline evidence checks, never real-model quality claims."""

import pytest
from app.agents.contracts import CriterionEvaluation, EvaluatorOutput
from app.application.interviews import _normalize_evaluation
from app.assessment.questions import get_questions
from app.evals.stage8a import (
    cases,
    contradiction_resolution_controls,
    evaluation,
    evaluator_controls,
    propagation,
)
from app.infrastructure.database import SessionLocal
from pydantic import TypeAdapter


def test_normalization_preserves_valid_repeated_quote_location():
    question = get_questions("backend-engineer")[0]
    answer = "I do not use locks. In the final fix I use locks."
    quote = "use locks"
    start = answer.rfind(quote)
    output = EvaluatorOutput(
        criteria=[
            CriterionEvaluation(
                criterion_id=c.id,
                score=0.5,
                start_offset=start,
                end_offset=start + len(quote),
                quote=quote,
            )
            for c in question.rubric
        ],
        reliability=0.8,
    )
    normalized = _normalize_evaluation(output, question, answer)
    assert normalized is not None
    assert all(item.start_offset == start for item in normalized.criteria)


def test_ambiguous_repeated_quote_with_invalid_offsets_is_rejected():
    question = get_questions("backend-engineer")[0]
    answer = "I do not use locks. In the final fix I use locks."
    output = EvaluatorOutput(
        criteria=[
            CriterionEvaluation(
                criterion_id=c.id, score=0.5, start_offset=0, end_offset=1, quote="use locks"
            )
            for c in question.rubric
        ],
        reliability=0.8,
    )
    assert _normalize_evaluation(output, question, answer) is None


def test_frozen_dataset_provenance_roles_and_categories():
    rows = cases()
    assert len(rows) == 36 and len({r["id"] for r in rows}) == 36
    assert len({r["role_id"] for r in rows}) == 3
    assert sum(r["split"] == "frozen_holdout" for r in rows) == 12
    assert all(
        r["provenance"] == "implementation_authored" and r["independent_review"] == "pending"
        for r in rows
    )
    assert {r["category"] for r in rows} == {
        "correct",
        "partial",
        "incorrect",
        "ambiguous",
        "contradictory",
        "unassessable",
    }


def test_fault_injection_is_separate_from_unmeasured_model_quality():
    result = evaluator_controls()
    assert result["real_provider"]["requests"] == 0
    assert result["real_provider"]["criterion_agreement"] is None
    generous = next(row for row in result["summary"] if row["control"] == "generous")
    assert generous["accepted"] == 36 and generous["false_positive_credit"] > 0
    assert (
        next(row for row in result["summary"] if row["control"] == "unavailable")["accepted"] == 0
    )


@pytest.mark.parametrize("defect", ["missing", "duplicate", "invented_quote"])
def test_structural_rejection_controls(defect):
    case = cases()[0]
    from app.assessment.questions import QuestionDefinition

    question = TypeAdapter(QuestionDefinition).validate_python(case["question"])
    output = evaluation(question, case["answer"], [0.9] * 3)
    if defect == "missing":
        output.criteria = output.criteria[:-1]
    elif defect == "duplicate":
        output.criteria[-1] = output.criteria[0]
    else:
        output.criteria[0].quote = "Candidate never wrote this claim"
    assert _normalize_evaluation(output, question, case["answer"]) is None


def test_unique_unicode_quote_is_repaired_using_python_codepoint_offsets():
    question = get_questions("backend-engineer")[0]
    answer = "🙂 Café: I verify the rollback."
    quote = "I verify the rollback."
    output = EvaluatorOutput(
        criteria=[
            CriterionEvaluation(
                criterion_id=c.id, score=0.5, start_offset=0, end_offset=1, quote=quote
            )
            for c in question.rubric
        ],
        reliability=0.8,
    )
    normalized = _normalize_evaluation(output, question, answer)
    assert normalized and all(
        item.start_offset == answer.index(quote) for item in normalized.criteria
    )


@pytest.mark.parametrize("role", ["ai-ml-engineer", "backend-engineer", "devops-sre-engineer"])
@pytest.mark.parametrize(
    "mode",
    [
        "correct",
        "generous",
        "harsh",
        "partially_supported",
        "unavailable",
        "contradictory",
        "repeated",
    ],
)
def test_controlled_propagation_and_history_preservation(role, mode):
    with SessionLocal() as db:
        result = propagation(db, role, mode)
        assert result["report_ciphertext_unchanged_on_reload"]
        if mode == "unavailable":
            assert result["aggregate_rows"] == 0
            assert result["report_classification"] == "answered_evaluation_unavailable"
            assert result["knowledge_state"] == "evaluation_unavailable"
        elif mode == "contradictory":
            assert result["report_classification"] == "unresolved_contradiction"
            assert result["knowledge_state"] == "contradictory"
        elif mode == "harsh":
            assert result["knowledge_state"] == "supported_weakness"
        elif mode == "generous":
            assert result["knowledge_state"] == "demonstrated"
        elif mode == "repeated":
            assert result["knowledge_state"] == "insufficient_evidence"
            assert result["traces"][-1]["independent_evidence"] == 1


def test_conflict_resolution_control_separates_flag_acceptance_from_semantic_support():
    with SessionLocal() as db:
        rows = {r["control"]: r for r in contradiction_resolution_controls(db)}
        assert not rows["strong_answer_only"]["application_resolved"]
        assert rows["explicit_correction"]["application_resolved"]
        unsupported = rows["unsupported_resolution_flag"]
        assert (
            unsupported["application_resolved"] and not unsupported["expected_semantic_resolution"]
        )
