"""Part 2 authored structural/fault controls; these are not independent human labels."""

import copy
import json
from dataclasses import replace

import pytest
from app.agents.contracts import CriterionEvaluation, EvaluatorOutput
from app.application.interviews import (
    _apply_evaluation,
    _normalize_evaluation,
    _question_for_turn,
    _valid_evaluation,
)
from app.assessment.provenance import diagnostics
from app.assessment.questions import get_questions
from app.assessment.shadow import Observation, assess
from app.config import get_settings
from app.evals.human_assessment import evaluate, identity
from app.infrastructure.database import SessionLocal
from app.infrastructure.models import AssessmentSession, CompetencyEvidence, InterviewTurn
from app.learning.catalog import RESOURCES, nodes
from app.learning.optimization import compare
from app.learning.schemas import Knowledge
from fastapi import HTTPException
from sqlalchemy import func, select

from tests.conftest import auth_header
from tests.test_objectives_revision import ScriptedAgents, confirmed_resume, role_session


def evaluation(question, answer, score=0.9, reliability=0.8):
    return EvaluatorOutput(
        criteria=[
            CriterionEvaluation(
                criterion_id=c.id, score=score, start_offset=0, end_offset=len(answer), quote=answer
            )
            for c in question.rubric
        ],
        reliability=reliability,
    )


def test_provenance_distinguishes_raw_repair_and_unverified_semantics():
    question = replace(get_questions("backend-engineer")[0], version="objectives.v1")
    answer = "A dictionary in one worker guarantees durable cross-worker idempotency."
    raw = evaluation(question, answer)
    raw.criteria[0].start_offset = 2
    normalized = _normalize_evaluation(raw, question, answer)
    assert normalized and normalized.criteria[0].score == 0.9
    result = diagnostics(raw, normalized, question, answer, "source-turn")
    assert result["references"][0]["location_status"] == "unique_repair"
    assert result["references"][1]["location_status"] == "exact"
    assert result["semantic_correctness"] == "unverified"
    assert "answer_completeness" not in result["metadata_present"]
    assert answer not in json.dumps(result) and "quote" not in result["references"][0]


def test_ambiguous_repaired_offsets_rejected_but_valid_occurrence_preserved():
    question = get_questions("backend-engineer")[0]
    answer = "I did not test recovery. Later I did test recovery."
    quote = "test recovery"
    raw = evaluation(question, answer)
    for c in raw.criteria:
        c.quote, c.start_offset, c.end_offset = quote, 1, 2
    assert _normalize_evaluation(raw, question, answer) is None
    for c in raw.criteria:
        c.start_offset = answer.rfind(quote)
        c.end_offset = c.start_offset + len(quote)
    assert _normalize_evaluation(raw, question, answer).criteria[0].start_offset == answer.rfind(
        quote
    )


def test_empty_reference_and_nonfinite_bypassed_models_are_not_accepted():
    question = get_questions("backend-engineer")[0]
    valid = evaluation(question, "answer")
    empty = valid.model_copy(deep=True)
    empty.criteria[0].quote = ""
    empty.criteria[0].end_offset = 0
    assert not _valid_evaluation(empty, question, "answer")
    for bad in (float("nan"), float("inf"), -0.1):
        assert not _valid_evaluation(
            valid.model_copy(update={"reliability": bad}), question, "answer"
        )


@pytest.mark.parametrize(
    "observations,kwargs,recommendation",
    [
        ([], {}, "more_targeted_evidence_needed"),
        ([], {"unavailable": True}, "evaluation_unavailable"),
        (
            [Observation("a", 0.9, 1), Observation("b", 0.95, 1)],
            {},
            "more_targeted_evidence_needed",
        ),
        ([Observation("a", 0.1, 1), Observation("b", 0.9, 1)], {}, "contradictory_evidence"),
        (
            [
                Observation("a", 0.9, 1, independently_reviewed=True),
                Observation("b", 0.95, 1, independently_reviewed=True),
            ],
            {},
            "evidence_sufficient",
        ),
    ],
)
def test_shadow_separates_strength_semantics_and_abstention(observations, kwargs, recommendation):
    result = assess(observations, **kwargs)
    assert result["recommendation"] == recommendation
    assert result["statistical_probability"] is None
    assert result["decision_confidence"] == "not_calibrated"


def test_shadow_never_counts_dependent_evidence_as_independent():
    result = assess([Observation("one", 0.99, 1)] * 20)
    assert result["independent_families"] == 1 and result["dependent_observations"] == 19
    assert result["recommendation"] == "more_targeted_evidence_needed"


@pytest.mark.parametrize("mode", ["off", "shadow"])
def test_actual_source_guard_and_private_diagnostics(client, monkeypatch, mode):
    monkeypatch.setenv("INTERVIEWFORGE_ASSESSMENT_SHADOW_MODE", mode)
    get_settings.cache_clear()
    fake = ScriptedAgents(score=0.9)
    monkeypatch.setattr("app.application.interviews.get_agent_adapter", lambda: fake)
    h = auth_header(client)
    rid = confirmed_resume(client, h)
    client.put("/api/consent", headers=h, json={"hosted_processing": True})
    sid = role_session(client, h, rid)
    live = client.post(f"/api/sessions/{sid}/start", headers=h).json()
    answer = "A synthetic shared map guarantees durable cross-worker transactions."
    response = client.post(
        f"/api/sessions/{sid}/answers",
        headers=h,
        json={"answer": answer, "idempotency_key": "source-guard"},
    )
    assert response.status_code == 200
    assert "criterion_provenance" not in response.text and "assessment_shadow" not in response.text
    with SessionLocal() as db:
        turn = db.get(InterviewTurn, live["turn"]["id"])
        session = db.get(AssessmentSession, sid)
        signals = turn.follow_up_signals
        assert signals["criterion_provenance"]["structural_acceptance"] is True
        assert answer not in json.dumps(signals["criterion_provenance"])
        assert ("assessment_shadow" in signals) == (mode == "shadow")
        if mode == "shadow":
            assert signals["assessment_shadow"]["semantic_status"] == "unverified"
        question = _question_for_turn(session, turn)
        before = db.scalar(select(func.count()).select_from(CompetencyEvidence))
        with pytest.raises(HTTPException, match="409"):
            _apply_evaluation(db, session, turn, question, evaluation(question, answer), answer)
        assert db.scalar(select(func.count()).select_from(CompetencyEvidence)) == before
        for changed in (
            replace(question, version="forged"),
            replace(question, id="another-question"),
        ):
            with pytest.raises(HTTPException):
                _apply_evaluation(db, session, turn, changed, evaluation(changed, answer), answer)
        turn.session_id = "another-session"
        with pytest.raises(HTTPException):
            _apply_evaluation(db, session, turn, question, evaluation(question, answer), answer)
        db.rollback()


def knowledge(state="supported_weakness"):
    return [
        Knowledge(topic_id=t, state=state, source_status="authored-control")
        for t in nodes()
        if t.startswith("ml.")
    ]


@pytest.mark.parametrize("minutes", [15, 90, 180, 360])
def test_optimizer_is_deterministic_bounded_and_keeps_original(minutes):
    source = knowledge()
    original = copy.deepcopy(source)
    result = compare("ai-ml-engineer", source, minutes)
    again = compare("ai-ml-engineer", source, minutes)
    assert result.experimental == again.experimental and source == original
    assert result.metrics["experimental_feasible"]
    assert result.metrics["visited_nodes"] <= 8191
    assert result.experimental.estimated_minutes <= minutes
    if result.metrics["incumbent_feasible"]:
        assert result.metrics["experimental_objective"] >= result.metrics["incumbent_objective"]
    seen = set()
    for action in result.experimental.actions:
        assert set(action.depends_on) <= seen
        seen.add(action.id)


def test_optimizer_missing_evidence_resources_and_remaining_budget():
    unknown = compare("ai-ml-engineer", knowledge("not_assessed"), 180)
    assert unknown.experimental.actions and all(
        a.kind == "diagnostic" for a in unknown.experimental.actions
    )
    absent = compare("ai-ml-engineer", knowledge(), 180, resources=())
    assert not any(a.resource_id for a in absent.experimental.actions)
    exhausted = compare("ai-ml-engineer", knowledge(), 180, available_minutes=0)
    assert exhausted.experimental.actions == []
    unavailable = tuple(replace(r, available=False) for r in RESOURCES)
    result = compare("ai-ml-engineer", knowledge(), 180, resources=unavailable)
    assert result.metrics["experimental_feasible"]
    with pytest.raises(ValueError):
        compare("ai-ml-engineer", knowledge(), 180, importance={"x": float("nan")})


def test_incumbent_planner_matches_preserved_pre_part2_source():
    import importlib.util
    from pathlib import Path

    from app.learning.planner import plan
    from app.roles.catalog import get_role

    source = Path("docs/verification/math-upgrade-final/baseline/planner.py")
    spec = importlib.util.spec_from_file_location("math_final_incumbent", source)
    baseline = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(baseline)
    for role_id in ("ai-ml-engineer", "backend-engineer", "devops-sre-engineer"):
        role = get_role(role_id)
        for state in ("not_assessed", "supported_weakness", "demonstrated"):
            frozen = [
                Knowledge(topic_id=t.id, state=state, source_status="authored-control")
                for c in role.competencies
                for t in c.subtopics
            ]
            for minutes in (90, 180, 360):
                assert plan(role_id, frozen, minutes, execution=True) == baseline.plan(
                    role_id, frozen, minutes, execution=True
                )


def test_source_provenance_does_not_log_unknown_criterion_payload():
    question = get_questions("backend-engineer")[0]
    raw = evaluation(question, "source")
    raw.criteria[0].criterion_id = "untrusted arbitrary instruction"
    result = diagnostics(raw, None, question, "source", "turn")
    assert result["criterion_identity_valid"] is False
    assert result["missing_criterion_count"] == 1 and result["unknown_criterion_count"] == 1
    assert "untrusted arbitrary instruction" not in json.dumps(result)


def test_missing_human_labels_do_not_become_calibration_or_zero_error():
    from pathlib import Path

    root = Path("docs/verification/stage8a/calibration-followup-20261020/reviewer-packet")
    cases = json.loads((root / "cases.json").read_text())
    reviews = [json.loads(p.read_text()) for p in sorted(root.glob("reviewer-*.json"))]
    result = evaluate(cases, reviews, [])
    assert result["completed_reviews"] == 0
    for key in ("false_mastery_rate", "criterion_score_error_mae", "brier_score"):
        assert result[key] is None


def synthetic_review_packet():
    cases = [
        {"review_id": "synthetic", "answer": "A synthetic source.", "rubric": [{"id": "concept"}]}
    ]
    review = {
        "reviewer_id": "synthetic-A",
        "technical_qualifications": "synthetic harness control",
        "completed_at": "synthetic-not-a-human-review",
        "independent_completed_before_discussion": True,
        "ratings": [
            {
                "review_id": "synthetic",
                "criteria": [
                    {
                        "criterion_id": "concept",
                        "score": 0.2,
                        "unable_to_score": False,
                        "reasoning": "authored test",
                        "evidence_quotes": ["synthetic source"],
                    }
                ],
            }
        ],
    }
    return cases, review


def test_human_harness_duplicate_unknown_and_unqualified_reviews_fail():
    cases, review = synthetic_review_packet()
    with pytest.raises(ValueError):
        evaluate(cases, [review, review], [])
    bad = copy.deepcopy(review)
    bad["ratings"][0]["criteria"][0]["evidence_quotes"] = ["not present"]
    with pytest.raises(ValueError):
        evaluate(cases, [bad], [])
    assert evaluate(cases, [review], [])["criterion_score_agreement_mae"] is None
    bad = copy.deepcopy(review)
    bad["reviewer_id"] = None
    with pytest.raises(ValueError):
        evaluate(cases, [bad], [])


def test_human_metrics_execute_only_with_explicit_adjudicated_labels():
    cases, first = synthetic_review_packet()
    second = copy.deepcopy(first)
    second["reviewer_id"] = "synthetic-B"
    predictions = [
        {
            "review_id": "synthetic",
            "assessment_classification": "demonstrated",
            "criteria": [
                {
                    "criterion_id": "concept",
                    "score": 0.9,
                    "technical_correctness": "correct",
                    "correctness_probability": 0.9,
                }
            ],
        }
    ]
    adjudication = {
        "adjudicator_id": "synthetic-C",
        "technical_qualifications": "authored unit test",
        "completed_at": "synthetic",
        "cases": [
            {
                "review_id": "synthetic",
                "assessment_classification": "weakness",
                "criteria": [
                    {
                        "criterion_id": "concept",
                        "score": 0.2,
                        "technical_correctness": "incorrect",
                        "prediction_evidence_entails": False,
                    }
                ],
            }
        ],
    }
    adjudication["packet_identity"] = identity(cases)
    adjudication["prediction_identity"] = identity(predictions)
    adjudication["reviews_identity"] = identity([first, second])
    result = evaluate(cases, [first, second], predictions, adjudication)
    assert result["false_mastery_rate"] == 1
    assert result["criterion_score_error_mae"] == pytest.approx(0.7)
    assert result["brier_score"] == pytest.approx(0.81)
    assert result["evidence_entailment_error_rate"] == 1
    predictions[0]["criteria"][0]["score"] = 0.8
    with pytest.raises(ValueError, match="revision"):
        evaluate(cases, [first, second], predictions, adjudication)
    adjudication["cases"][0]["assessment_classification"] = "insufficient"
    label = adjudication["cases"][0]["criteria"][0]
    label["technical_correctness"], label["score"] = "unassessable", None
    predictions[0]["criteria"][0]["score"] = None
    adjudication["prediction_identity"] = identity(predictions)
    result = evaluate(cases, [first, second], predictions, adjudication)
    assert result["criterion_score_error_mae"] is None
    assert result["brier_score"] is None and result["unassessable_evaluation_rate"] == 0
