"""Evaluate declared independent reviews. No string-based technical-truth labels."""

import hashlib
import json
import math
from itertools import combinations
from typing import Any


def identity(value: object) -> str:
    return hashlib.sha256(
        json.dumps(value, sort_keys=True, separators=(",", ":")).encode()
    ).hexdigest()


def evaluate(
    cases: list[dict[str, Any]],
    reviews: list[dict[str, Any]],
    predictions: list[dict[str, Any]],
    adjudication: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Scores use the existing packet; optional explicit adjudication enables truth metrics.

    Independence/qualifications are declarations requiring external verification, not a
    property this executable can establish. LLM reliability is never a probability here.
    """
    expected: dict[tuple[str, str], dict[str, Any]] = {}
    answers = {}
    for case in cases:
        rid = str(case["review_id"])
        if rid in answers:
            raise ValueError("Duplicate packet case")
        answers[rid] = str(case["answer"])
        rubric = case["rubric"]
        assert isinstance(rubric, list)
        for item in rubric:
            expected[(rid, str(item["id"]))] = item
    completed, identities = [], set()
    for review in reviews:
        if not review.get("reviewer_id") and not review.get("completed_at"):
            continue  # Existing blank forms remain pending, not zero-valued labels.
        reviewer_key = review.get("reviewer_id")
        if (
            not isinstance(reviewer_key, str)
            or not reviewer_key.strip()
            or reviewer_key in identities
            or not isinstance(review.get("technical_qualifications"), str)
            or not review["technical_qualifications"].strip()
            or not isinstance(review.get("completed_at"), str)
            or not review["completed_at"].strip()
            or review.get("independent_completed_before_discussion") is not True
        ):
            raise ValueError("Independent review declarations missing or duplicated")
        identities.add(reviewer_key)
        ratings = review.get("ratings")
        if not isinstance(ratings, list):
            raise ValueError("Review ratings missing")
        values: dict[tuple[str, str], float | None] = {}
        for rating in ratings:
            rid = str(rating.get("review_id"))
            for criterion in rating.get("criteria", []):
                key = rid, str(criterion.get("criterion_id"))
                if key not in expected or key in values:
                    raise ValueError("Unknown or duplicate review criterion")
                if not criterion.get("reasoning"):
                    raise ValueError("Review reasoning required")
                if criterion.get("unable_to_score") is True:
                    if criterion.get("score") is not None:
                        raise ValueError("Abstentions cannot simultaneously assign a score")
                    values[key] = None
                    continue
                score = criterion.get("score")
                if (
                    criterion.get("unable_to_score") is not False
                    or isinstance(score, bool)
                    or not isinstance(score, (int, float))
                    or not math.isfinite(score)
                    or not 0 <= score <= 1
                ):
                    raise ValueError("Invalid review score or abstention")
                quotes = criterion.get("evidence_quotes")
                if (
                    not isinstance(quotes, list)
                    or not quotes
                    or any(not isinstance(q, str) or not q or q not in answers[rid] for q in quotes)
                ):
                    raise ValueError("Review quotes must be exact source references")
                values[key] = float(score)
        if set(values) != set(expected):
            raise ValueError("Review must cover every criterion, including explicit abstentions")
        completed.append(values)
    disagreements = []
    for a, b in combinations(completed, 2):
        for key in expected:
            left, right = a[key], b[key]
            if left is not None and right is not None:
                disagreements.append(abs(left - right))
    result: dict[str, Any] = {
        "version": "human-assessment-benchmark.v1",
        "completed_reviews": len(completed),
        "independence": "declared_only_requires_external_verification"
        if completed
        else "no_completed_reviews",
        "criterion_score_agreement_mae": sum(disagreements) / len(disagreements)
        if disagreements
        else None,
        "human_assessment_coverage": sum(v is not None for r in completed for v in r.values())
        / (len(expected) * len(completed))
        if expected and completed
        else None,
        "criterion_score_error_mae": None,
        "false_mastery_rate": None,
        "false_weakness_rate": None,
        "evidence_entailment_error_rate": None,
        "technical_correctness_accuracy": None,
        "partial_credit_mae": None,
        "unassessable_evaluation_rate": None,
        "evaluation_coverage": None,
        "brier_score": None,
        "semantic_gate": "blocked_missing_independent_reviews_or_adjudication",
        "reliability_calibration": "not_a_correctness_probability",
    }
    prediction_map: dict[tuple[str, str], dict[str, Any]] = {}
    case_predictions = {}
    reference_errors = []
    for prediction in predictions:
        rid = str(prediction.get("review_id"))
        if rid not in answers or rid in case_predictions:
            raise ValueError("Unknown or duplicate prediction case")
        case_predictions[rid] = prediction
        for criterion in prediction.get("criteria", []):
            key = rid, str(criterion.get("criterion_id"))
            if key not in expected or key in prediction_map:
                raise ValueError("Unknown or duplicate prediction criterion")
            score = criterion.get("score")
            if score is not None and (
                isinstance(score, bool)
                or not isinstance(score, (float, int))
                or not math.isfinite(score)
                or not 0 <= score <= 1
            ):
                raise ValueError("Invalid predicted score")
            prediction_map[key] = criterion
            if "correctness_probability" in criterion:
                probability = criterion["correctness_probability"]
                if (
                    isinstance(probability, bool)
                    or not isinstance(probability, (int, float))
                    or not math.isfinite(probability)
                    or not 0 <= probability <= 1
                ):
                    raise ValueError("Explicit correctness probability must be finite and bounded")
            if score is not None:
                quote = criterion.get("quote")
                start, end = criterion.get("start_offset"), criterion.get("end_offset")
                exact = (
                    isinstance(quote, str)
                    and bool(quote)
                    and isinstance(start, int)
                    and not isinstance(start, bool)
                    and isinstance(end, int)
                    and not isinstance(end, bool)
                    and 0 <= start < end <= len(answers[rid])
                    and answers[rid][start:end] == quote
                )
                reference_errors.append(not exact)
        if {k for k in prediction_map if k[0] == rid} != {k for k in expected if k[0] == rid}:
            raise ValueError(
                "Each predicted case must contain every criterion or explicit null scores"
            )
    result["exact_reference_error_rate"] = (
        sum(reference_errors) / len(reference_errors) if reference_errors else None
    )
    if predictions:
        result["evaluation_coverage"] = sum(
            p.get("score") is not None for p in prediction_map.values()
        ) / len(expected)
    if not adjudication or len(completed) < 2:
        return result
    if adjudication.get("packet_identity") != identity(cases) or adjudication.get(
        "prediction_identity"
    ) != identity(predictions):
        raise ValueError("Adjudication must bind the exact packet and prediction revision")
    if adjudication.get("reviews_identity") != identity(reviews):
        raise ValueError("Adjudication must bind the exact independent review revisions")
    if (
        not adjudication.get("completed_at")
        or not adjudication.get("adjudicator_id")
        or adjudication["adjudicator_id"] in identities
        or not adjudication.get("technical_qualifications")
    ):
        raise ValueError("Separate adjudication declarations required")
    labels = adjudication.get("cases")
    if not isinstance(labels, list):
        raise ValueError("Adjudicated cases missing")
    errors, entailment, correctness, partial, brier = [], [], [], [], []
    mastery, weakness, unassessable_evaluations = [], [], []
    seen_cases, seen_keys = set(), set()
    for label in labels:
        rid = str(label.get("review_id"))
        if rid not in answers or rid in seen_cases:
            raise ValueError("Unknown or duplicate adjudicated case")
        seen_cases.add(rid)
        classification = label.get("assessment_classification")
        if classification not in {"demonstrated", "weakness", "insufficient", "unavailable"}:
            raise ValueError("Explicit independently adjudicated classification required")
        predicted_class = case_predictions.get(rid, {}).get("assessment_classification")
        if predicted_class == "demonstrated":
            mastery.append(classification != "demonstrated")
        if predicted_class == "weakness":
            weakness.append(classification != "weakness")
        for criterion in label.get("criteria", []):
            key = rid, str(criterion.get("criterion_id"))
            if key not in expected or key in seen_keys:
                raise ValueError("Invalid adjudicated criterion")
            seen_keys.add(key)
            score = criterion.get("score")
            truth = criterion.get("technical_correctness")
            pred = prediction_map.get(key, {})
            if truth == "unassessable":
                if score is not None:
                    raise ValueError("Unassessable judgments must abstain from numeric scores")
                unassessable_evaluations.append(pred.get("score") is not None)
                continue
            if (
                isinstance(score, bool)
                or not isinstance(score, (int, float))
                or not math.isfinite(score)
                or not 0 <= score <= 1
                or truth not in {"correct", "partial", "incorrect", "unassessable"}
            ):
                raise ValueError("Invalid adjudicated technical label")
            if pred.get("score") is None:
                continue
            error = abs(float(pred["score"]) - score)
            errors.append(error)
            if truth == "partial":
                partial.append(error)
            entails = criterion.get("prediction_evidence_entails")
            if isinstance(entails, bool):
                entailment.append(not entails)
            if pred.get("technical_correctness") in {
                "correct",
                "partial",
                "incorrect",
                "unassessable",
            }:
                correctness.append(pred["technical_correctness"] == truth)
            if "correctness_probability" in pred and truth in {"correct", "incorrect"}:
                probability = pred["correctness_probability"]
                if (
                    isinstance(probability, bool)
                    or not isinstance(probability, (float, int))
                    or not math.isfinite(probability)
                    or not 0 <= probability <= 1
                ):
                    raise ValueError("Explicit correctness probability must be finite and bounded")
                brier.append((probability - int(truth == "correct")) ** 2)
    for name, metric_values in [
        ("criterion_score_error_mae", errors),
        ("partial_credit_mae", partial),
        ("evidence_entailment_error_rate", entailment),
        ("technical_correctness_accuracy", correctness),
        ("false_mastery_rate", mastery),
        ("false_weakness_rate", weakness),
        ("brier_score", brier),
        ("unassessable_evaluation_rate", unassessable_evaluations),
    ]:
        result[name] = sum(metric_values) / len(metric_values) if metric_values else None
    result["adjudicated_criteria"] = len(seen_keys)
    result["semantic_gate"] = (
        "scored_declared_reviews_requires_external_validation"
        if seen_keys
        else "blocked_no_adjudicated_labels"
    )
    return result
