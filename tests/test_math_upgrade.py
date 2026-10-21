"""Synthetic mathematical/structural checks; never semantic model-quality labels."""

import copy
import math

import pytest
from app.agents.contracts import CriterionEvaluation, EvaluatorOutput
from app.application.interviews import _plan_after_answer
from app.assessment.measurement import (
    criterion_mapping,
    criterion_target,
    experimental_diagnostics,
    independent_observations,
    information_gains,
)
from app.assessment.objectives import select_objective
from app.config import get_settings
from app.infrastructure.database import SessionLocal
from app.infrastructure.models import AssessmentSession, CompetencyEvidence, InterviewTurn

from tests.conftest import auth_header
from tests.test_objectives_revision import ScriptedAgents, confirmed_resume, role_session, state


def test_feature_defaults_and_mapping_boundary():
    settings = get_settings()
    assert settings.measurement_selector_mode == "off"
    assert settings.criterion_targeted_followups is True
    assert criterion_mapping("objectives.v1", "verification", "a") == {"a": 1}
    assert not criterion_mapping("legacy", "verification", "a")
    assert not criterion_mapping("objectives.v1", "invented", "a")


@pytest.mark.parametrize("count", [0, 1, 2, 50])
def test_cholesky_matches_closed_form_for_repeated_observations(count):
    gains = information_gains(["a", "b"], [{"a": 1}] * count, [{"a": 1}, {"b": 1}, {}])
    assert gains == pytest.approx([math.log1p(1 / (1 + count)), math.log(2), 0])


def test_cholesky_near_singular_non_axis_vectors_matches_numpy():
    np = pytest.importorskip("numpy")
    from app.assessment.measurement import normalize_vector

    vectors = [{"a": 1, "b": 1}, {"a": 1, "b": 1 + 1e-14}]
    matrix = np.eye(2)
    for vector in vectors:
        row = np.array(list(normalize_vector(vector).values()))
        matrix += np.outer(row, row)
    before = np.linalg.slogdet(matrix)[1]
    expected = np.linalg.slogdet(matrix + np.array([[1, 0], [0, 0]]))[1] - before
    assert information_gains(["a", "b"], vectors, [{"a": 1}])[0] == pytest.approx(expected)


@pytest.mark.parametrize("bad", [float("nan"), float("inf"), -1])
def test_bad_measurements_rejected(bad):
    with pytest.raises(ValueError):
        information_gains(["a"], [{"a": bad}], [{"a": 1}])


def test_empty_and_singular_spectral_diagnostics():
    empty = experimental_diagnostics(["a", "b"], [])
    assert empty["matrix_rank"] == 0 and empty["effective_rank"] == 0
    repeated = experimental_diagnostics(["a", "b"], [{"a": 1}] * 3)
    assert repeated["matrix_rank"] == 1
    assert repeated["effective_rank"] == pytest.approx(1)
    assert repeated["directional_redundancy"] == 1
    assert len(repeated["poorly_observed_directions"]) == 1


def test_optional_numpy_absence_is_explicit(monkeypatch):
    import sys

    monkeypatch.setitem(sys.modules, "numpy", None)
    result = experimental_diagnostics(["a"], [{"a": 1}])
    assert result["spectral_status"] == "numpy_unavailable"
    assert result["matrix_rank"] is None


def observations_fixture():
    turn = InterviewTurn(
        id="t",
        session_id="s",
        primary_competency_id="a",
        rubric_snapshot={"version": "objectives.v1", "rubric": [{"id": "concept"}]},
    )
    common = dict(
        session_id="s",
        turn_id="t",
        competency_id="a",
        novelty_family="family",
        score=0.9,
        reliability=0.8,
        start_offset=0,
        end_offset=5,
    )
    return turn, [
        CompetencyEvidence(criterion_id="aggregate", **common),
        CompetencyEvidence(criterion_id="concept", **common),
    ]


def test_observations_do_not_duplicate_scalar_or_dependent_evidence():
    turn, evidence = observations_fixture()
    assert independent_observations(["a"], [turn], evidence * 3) == [{"a": 1}]
    evidence[-1].reliability = 0.01
    assert independent_observations(["a"], [turn], evidence) == [{"a": 1}]
    evidence[-1].end_offset = 0
    assert not independent_observations(["a"], [turn], evidence)


@pytest.mark.parametrize(
    "field,value",
    [
        ("session_id", "other"),
        ("competency_id", "b"),
        ("criterion_id", "unknown"),
        ("reliability", 0),
    ],
)
def test_observations_require_attribution(field, value):
    turn, evidence = observations_fixture()
    setattr(evidence[-1], field, value)
    assert not independent_observations(["a", "b"], [turn], evidence)


def test_shadow_uses_same_candidates_and_preserves_incumbent():
    states = [state(), state("backend.python")]
    args = (
        "backend-engineer",
        states,
        [],
        None,
        None,
        "switch_competency",
        None,
        "optimized_adaptive",
    )
    baseline = select_objective(*args)
    shadow = {}
    measurement = {
        "experimental": {
            "basis": [s.competency_id for s in states],
            "vectors": [{"backend.api-design": 1}],
        }
    }
    actual = select_objective(*args, measurement=measurement, shadow_result=shadow)
    assert actual[0] == baseline[0] and actual[2] == baseline[2]
    assert shadow["selected"] in shadow["eligible"]
    assert shadow["gain"] >= shadow["incumbent_gain"]
    assert shadow["selected_competency"] == "backend.python"
    assert information_gains([], [], [{}]) == [0]


def test_numerical_failure_keeps_incumbent():
    states = [state()]
    args = (
        "backend-engineer",
        states,
        [],
        None,
        None,
        "switch_competency",
        None,
        "optimized_adaptive",
    )
    baseline = select_objective(*args)
    shadow = {}
    result = select_objective(
        *args,
        measurement={
            "experimental": {
                "basis": [states[0].competency_id],
                "vectors": [{states[0].competency_id: float("nan")}],
            }
        },
        shadow_result=shadow,
    )
    assert result[0] == baseline[0]
    assert shadow["status"] == "incumbent_fallback"


def test_criterion_target_preserves_rubric_tie_order_and_missing_metadata():
    target = criterion_target(
        "objectives.v1", [("verification", 0.2, "Validate"), ("concept", 0.2, "Explain")]
    )
    assert target["criterion_id"] == "verification" and target["method"] == "validation"
    assert not criterion_target("old", [("verification", 0, "Validate")])
    assert not criterion_target("objectives.v1", [("concept", 0.45, "Explain")])


@pytest.mark.parametrize("flags", [False, True])
def test_fake_provider_full_api_pipeline_and_snapshot_preservation(client, monkeypatch, flags):
    from sqlalchemy import select

    if flags:
        monkeypatch.setenv("INTERVIEWFORGE_MEASUREMENT_SELECTOR_MODE", "shadow")
        monkeypatch.setenv("INTERVIEWFORGE_CRITERION_TARGETED_FOLLOWUPS", "true")
        get_settings.cache_clear()
    headers = auth_header(client)
    resume_id = confirmed_resume(client, headers)
    agents = ScriptedAgents()
    monkeypatch.setattr("app.application.interviews.get_agent_adapter", lambda: agents)
    client.put("/api/consent", headers=headers, json={"hosted_processing": True})
    session_id = role_session(client, headers, resume_id)
    response = client.post(f"/api/sessions/{session_id}/start", headers=headers)
    assert response.status_code == 200
    live = response.json()
    assert live["generation_state"] == "dynamic"
    with SessionLocal() as db:
        snapshot = copy.deepcopy(db.get(InterviewTurn, live["turn"]["id"]).rubric_snapshot)
    payload = {
        "answer": "I validated the API contracts before invoking the transaction boundary.",
        "idempotency_key": "math-answer",
    }
    first = client.post(f"/api/sessions/{session_id}/answers", headers=headers, json=payload)
    assert first.status_code == 200
    call_count = len(agents.requests)
    duplicate = client.post(f"/api/sessions/{session_id}/answers", headers=headers, json=payload)
    assert duplicate.status_code == 200 and len(agents.requests) == call_count
    with SessionLocal() as db:
        assert db.get(InterviewTurn, live["turn"]["id"]).rubric_snapshot == snapshot
        assert (
            len(
                list(
                    db.scalars(
                        select(InterviewTurn).where(
                            InterviewTurn.session_id == session_id,
                            InterviewTurn.encrypted_answer.is_not(None),
                        )
                    )
                )
            )
            == 1
        )
    assert "shadow_gain" not in first.text and "criterion_target" not in first.text


def test_criterion_followup_persistence_and_contradiction_priority(client, monkeypatch):
    from app.application.interviews import _question_for_turn

    monkeypatch.setenv("INTERVIEWFORGE_CRITERION_TARGETED_FOLLOWUPS", "true")
    get_settings.cache_clear()
    headers = auth_header(client)
    sid = role_session(client, headers, confirmed_resume(client, headers))
    live = client.post(f"/api/sessions/{sid}/start", headers=headers).json()
    with SessionLocal() as db:
        session = db.get(AssessmentSession, sid)
        turn = db.get(InterviewTurn, live["turn"]["id"])
        question = _question_for_turn(session, turn)
        raw_snapshot = copy.deepcopy(turn.rubric_snapshot)
        evaluation = EvaluatorOutput(
            criteria=[
                CriterionEvaluation(
                    criterion_id=c.id,
                    score=0.1 if c.id == "verification" else 0.9,
                    start_offset=0,
                    end_offset=5,
                    quote="valid",
                )
                for c in question.rubric
            ],
            reliability=1,
        )
        action = _plan_after_answer(db, session, turn, evaluation, 0.66, False)
        assert action.action == "verify_gap"
        assert turn.follow_up_signals["criterion_target"]["method"] == "validation"
        db.commit()
        db.refresh(turn)
        assert turn.follow_up_signals["criterion_target"]["criterion_id"] == "verification"
        assert turn.rubric_snapshot == raw_snapshot
        evaluation.contradiction_signals = ["validated conflict"]
        action = _plan_after_answer(db, session, turn, evaluation, 0.66, False)
        assert action.action == "resolve_contradiction"


def test_targeted_method_stays_within_fresh_guarded_objectives(monkeypatch):
    monkeypatch.setenv("INTERVIEWFORGE_CRITERION_TARGETED_FOLLOWUPS", "false")
    get_settings.cache_clear()
    from app.application.interviews import _criterion_followup_context
    from app.assessment.objectives import Objective
    from app.roles.catalog import get_role

    role = get_role("backend-engineer")
    topic = role.competencies[0].subtopics[0]
    prior = InterviewTurn(
        id="prior",
        session_id="s",
        sequence=1,
        primary_competency_id=role.competencies[0].id,
        assessment_objective={"subtopic_id": topic.id},
        question_intent="switch_competency",
    )
    states = [state(role.competencies[0].id)]
    selected, _, _ = select_objective(
        role.id,
        states,
        [prior],
        None,
        states[0].competency_id,
        "verify_gap",
        0.35,
        "optimized_adaptive",
        criterion_method="validation",
        remaining_questions=5,
    )
    assert selected.topic.id == topic.id and selected.method == "validation"
    assert not _criterion_followup_context(prior, selected)  # default flag disables context
    assert (
        selected.signature
        != Objective(
            selected.competency_id,
            selected.topic,
            "mechanism",
            selected.scenario,
            selected.difficulty,
            selected.intent,
            None,
        ).signature
    )


def test_targeted_api_uses_accepted_verification_gap(client, monkeypatch):
    from app.agents.deepseek import AgentRole

    class VerificationGap(ScriptedAgents):
        def invoke(self, *args, **kwargs):
            result = super().invoke(*args, **kwargs)
            if args[0] == AgentRole.EVALUATOR and isinstance(result.payload, EvaluatorOutput):
                for criterion in result.payload.criteria:
                    criterion.score = 0.1 if criterion.criterion_id == "verification" else 0.9
            return result

    monkeypatch.setenv("INTERVIEWFORGE_CRITERION_TARGETED_FOLLOWUPS", "true")
    get_settings.cache_clear()
    agents = VerificationGap(score=0.9)
    monkeypatch.setattr("app.application.interviews.get_agent_adapter", lambda: agents)
    headers = auth_header(client)
    sid = role_session(client, headers, confirmed_resume(client, headers))
    client.put("/api/consent", headers=headers, json={"hosted_processing": True})
    initial = client.post(f"/api/sessions/{sid}/start", headers=headers)
    assert initial.status_code == 200
    response = client.post(
        f"/api/sessions/{sid}/answers",
        headers=headers,
        json={
            "answer": "I checked the API contract and used a transaction for the database changes.",
            "idempotency_key": "verification-gap",
        },
    )
    assert response.status_code == 200
    targeted = [r for r in agents.requests if r["follow_up_signals"].get("criterion_target")]
    assert targeted
    assert targeted[-1]["assessment_objective"]["evidence_objective"] == "validation"
    assert targeted[-1]["follow_up_signals"]["criterion_target"]["criterion_id"] == "verification"
    assert "score" not in targeted[-1]["follow_up_signals"]["criterion_target"]


def test_information_gain_properties_and_permutation():
    import random

    randomizer = random.Random(20261020)
    for _ in range(30):
        observation = {key: randomizer.random() for key in ("a", "b", "c")}
        candidate = {key: randomizer.random() for key in ("a", "b", "c")}
        first = information_gains(["a", "b", "c"], [observation], [candidate])[0]
        repeated = information_gains(["a", "b", "c"], [observation] * 2, [candidate])[0]
        permuted = information_gains(["c", "a", "b"], [observation], [candidate])[0]
        assert 0 <= repeated <= first <= math.log(2) + 1e-12
        assert first == pytest.approx(permuted)
