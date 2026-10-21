"""Synthetic evidence-contract regressions, not independent semantic accuracy."""

import hashlib
import json
from pathlib import Path

import pytest
from app.agents.contracts import CriterionEvaluation, EvaluatorOutput
from app.agents.deepseek import AgentRole, InvocationResult
from app.application.interviews import (
    _apply_evaluation,
    _normalize_evaluation,
    _question_for_turn,
    _valid_evaluation,
)
from app.application.reports import _facts
from app.assessment.provenance import diagnostics
from app.assessment.questions import get_questions
from app.infrastructure.crypto import decrypt_text
from app.infrastructure.database import SessionLocal
from app.infrastructure.models import (
    AssessmentSession,
    CompetencyEvidence,
    InterviewTurn,
    PlannerAction,
    SessionCompetencyState,
)
from app.learning.evidence import project
from app.roles.catalog import get_role
from fastapi import HTTPException
from pydantic import ValidationError
from sqlalchemy import select

from tests.conftest import auth_header
from tests.test_objectives_revision import ScriptedAgents, confirmed_resume, role_session

ROOT = Path("tests/fixtures/evaluator_phase2")


def cases(split):
    manifest = json.loads((ROOT / "manifest.json").read_text())
    path = ROOT / f"{split}.json"
    assert hashlib.sha256(path.read_bytes()).hexdigest() == manifest["files"][path.name]
    return json.loads(path.read_text())


def normalized(case, question=None):
    try:
        output = EvaluatorOutput.model_validate(case)
    except ValidationError:
        return None
    return _normalize_evaluation(
        output, question or get_questions("backend-engineer")[0], case["answer"]
    )


@pytest.mark.parametrize("case", cases("development"), ids=lambda c: c["id"])
def test_development_contract(case):
    accepted = normalized(case)
    assert (accepted is not None) == case["expected"]
    if accepted:
        assert _valid_evaluation(accepted, get_questions("backend-engineer")[0], case["answer"])
        for criterion in accepted.criteria:
            for span in [criterion, *criterion.additional_evidence]:
                if span.quote:
                    assert case["answer"][span.start_offset : span.end_offset] == span.quote
            original = next(
                c for c in case["criteria"] if c["criterion_id"] == criterion.criterion_id
            )
            assert criterion.score == original["score"]


@pytest.mark.parametrize("case", cases("holdout"), ids=lambda c: c["id"])
def test_separate_holdout_contract(case):
    assert (normalized(case) is not None) == case["expected"]


@pytest.mark.parametrize("score", [0, 1])
def test_missing_evidence_cannot_carry_positive_or_negative_score(score):
    with pytest.raises(ValidationError):
        CriterionEvaluation(criterion_id="verification", evidence_status="unobserved", score=score)


@pytest.mark.parametrize("status,score", [("supported", 0.1), ("contradicted", 0.9)])
def test_judgment_and_score_must_agree(status, score):
    with pytest.raises(ValidationError):
        CriterionEvaluation(
            criterion_id="concept",
            evidence_status=status,
            score=score,
            quote="source",
            start_offset=0,
            end_offset=6,
        )


def test_additional_span_is_validated_and_diagnostics_cannot_attach_to_abstention():
    case = next(c for c in cases("development") if c["id"] == "multiple_spans")
    raw = EvaluatorOutput.model_validate(case)
    raw.criteria[0].additional_evidence[0].start_offset = 2
    fixed = _normalize_evaluation(raw, get_questions("backend-engineer")[0], case["answer"])
    assert fixed and fixed.criteria[0].additional_evidence[0].start_offset > 2
    result = diagnostics(raw, fixed, get_questions("backend-engineer")[0], case["answer"], "t")
    assert result["references"][0]["additional_spans"]
    missing = next(c for c in cases("development") if c["id"] == "unaddressed_criterion")
    missing["diagnostics"] = [
        dict(
            kind="gap",
            criterion_id="verification",
            quote=missing["answer"],
            start_offset=0,
            end_offset=len(missing["answer"]),
        )
    ]
    assert normalized(missing).diagnostics == []


class EvidenceFake(ScriptedAgents):
    def __init__(self, case):
        super().__init__(score=None)
        self.case, self.evaluator_prompts, self.evaluator_count = case, [], 0

    def invoke(self, role, system_prompt, user_prompt, output_type, strict_schema=False):
        if role == AgentRole.EVALUATOR:
            self.evaluator_prompts.append(system_prompt)
            self.evaluator_count += 1
            try:
                payload = EvaluatorOutput.model_validate(self.case)
            except ValidationError:
                return InvocationResult(None, "offline-fake", "fallback", "schema_validation", 1)
            return InvocationResult(payload, "offline-fake", "success", None, 1, http_status=200)
        return super().invoke(role, system_prompt, user_prompt, output_type, strict_schema)


@pytest.mark.parametrize(
    "case_id",
    [
        "fully_correct",
        "fully_incorrect",
        "zero_weight",
        "unaddressed_criterion",
        "explicit_misconception",
        "ambiguous",
        "empty",
        "partially_correct",
        "contradictory_answer",
        "multiple_spans",
        "fabricated",
    ],
)
def test_complete_api_persistence_and_deterministic_planner(client, monkeypatch, case_id):
    case = next(
        c
        for c in cases("development")
        if c["id"] == ("fully_correct" if case_id == "zero_weight" else case_id)
    )
    if case_id == "zero_weight":
        case["reliability"] = 0
    fake = EvidenceFake(case)
    monkeypatch.setattr("app.application.interviews.get_agent_adapter", lambda: fake)
    headers = auth_header(client)
    resume = confirmed_resume(client, headers)
    client.put("/api/consent", headers=headers, json={"hosted_processing": True})
    sid = role_session(client, headers, resume)
    first = client.post(f"/api/sessions/{sid}/start", headers=headers).json()
    # Preserve the endpoint's existing rejection of a blank submission.
    if case_id == "empty":
        answer = " "
    else:
        answer = case["answer"]
    response = client.post(
        f"/api/sessions/{sid}/answers",
        headers=headers,
        json={"answer": answer, "idempotency_key": "phase2-once"},
    )
    if case_id == "empty":
        assert response.status_code == 409
        assert fake.evaluator_count == 0
        return
    assert response.status_code == 200, response.text
    with SessionLocal() as db:
        turn = db.get(InterviewTurn, first["turn"]["id"])
        session = db.get(AssessmentSession, sid)
        state = db.scalar(
            select(SessionCompetencyState).where(
                SessionCompetencyState.session_id == sid,
                SessionCompetencyState.competency_id == turn.primary_competency_id,
            )
        )
        rows = list(
            db.scalars(select(CompetencyEvidence).where(CompetencyEvidence.turn_id == turn.id))
        )
        action = db.scalar(select(PlannerAction).where(PlannerAction.after_turn_id == turn.id))
        expected = normalized(case)
        observed = [c for c in expected.criteria if c.score is not None] if expected else []
        complete = len(observed) == 3 and expected.reliability > 0
        assert len(rows) == len(observed) + int(complete)
        assert all(decrypt_text(row.encrypted_quote) in answer for row in rows)
        assert action.source == "deterministic"
        if complete:
            aggregate = next(r for r in rows if r.criterion_id == "aggregate")
            score = sum(c.score * w for c, w in zip(expected.criteria, [0.35, 0.35, 0.30]))
            assert aggregate.score == pytest.approx(score)
            assert state.mastery == pytest.approx(0.5 + (score - 0.5) * 0.30 * 0.8)
            assert state.uncertainty == pytest.approx(1 - 0.50 * 0.8)
            if case_id == "fully_incorrect":
                assert state.mastery < 0.5
                assert action.approved_action == "verify_gap"
            assert state.evidence_count == state.independent_evidence_count == 1
            assert turn.status == "evaluated"
        else:
            assert turn.status == "evaluated_without_evidence"
            assert state.mastery == 0.5 and state.uncertainty == 1
            assert state.evidence_count == state.independent_evidence_count == 0
            assert not state.contradiction_count
            assert action.approved_action == "verify_gap"  # clarification, not verified deficit
            assert action.reason_codes == [
                "evaluation_incomplete_clarification"
                if expected
                else "evaluation_unavailable_clarification"
            ]
            assert "aggregate" not in {r.criterion_id for r in rows}
            facts = _facts(db, session)
            topic_states = project(db, sid, get_role("backend-engineer"), facts)
            assert all(k.state not in {"demonstrated", "supported_weakness"} for k in topic_states)
            if expected:
                fact = next(
                    f
                    for f in facts["competencies"]
                    if f["competency_id"] == turn.primary_competency_id
                )
                assert fact["status"] == "insufficient_evidence"
                assert "insufficient_evidence" in {k.state for k in topic_states}
        if expected:
            observations = turn.follow_up_signals["criterion_observations"]
            assert [c["status"] for c in observations["criteria"]] == [
                c.evidence_status for c in expected.criteria
            ]
            assert "quote" not in json.dumps(observations)
            context = fake.requests[-1]["follow_up_signals"]["answer_context"]
            assert "score" not in json.dumps(context)
            assert context["criteria_needing_evidence"] == [
                c.criterion_id
                for c in expected.criteria
                if c.evidence_status in {"unobserved", "ambiguous"}
            ]
            assert context["evaluation_state"] == ("accepted" if complete else "partial")
            with pytest.raises(HTTPException):
                _apply_evaluation(
                    db, session, turn, _question_for_turn(session, turn), expected, answer
                )
        assert fake.evaluator_count == (2 if case_id == "fabricated" else 1)
        assert (
            "unobserved" in fake.evaluator_prompts[0] and "score null" in fake.evaluator_prompts[0]
        )
    # Duplicate submission cannot duplicate evidence or cause new Evaluator work.
    again = client.post(
        f"/api/sessions/{sid}/answers",
        headers=headers,
        json={"answer": answer, "idempotency_key": "phase2-once"},
    )
    assert again.status_code == 200
    assert fake.evaluator_count == (2 if case_id == "fabricated" else 1)
    finished = client.post(f"/api/sessions/{sid}/finish", headers=headers)
    assert finished.status_code == 200
    report = client.get(f"/api/sessions/{sid}/report", headers=headers)
    assert report.status_code == 200
    if not complete:
        assert report.json()["scoring"]["overall_score"] is None


def test_all_unscored_criteria_require_zero_reliability():
    case = next(c for c in cases("development") if c["id"] == "ambiguous")
    case["reliability"] = 1
    # Nothing was observed, so confidence in observations is forced to zero.
    assert EvaluatorOutput.model_validate(case).reliability == 0


def test_whitespace_cannot_support_a_scored_criterion():
    item = CriterionEvaluation(
        criterion_id="concept", score=1, quote=" ", start_offset=0, end_offset=1
    )
    assert item.score is None and item.evidence_status == "ambiguous"


def test_ambiguous_quote_still_needs_an_unambiguous_source_location():
    case = next(c for c in cases("development") if c["id"] == "ambiguous")
    case["answer"] = "It depends. It depends."
    case["criteria"][0].update(quote="It depends.", start_offset=1, end_offset=2)
    assert normalized(case) is None
    case["criteria"][0].update(start_offset=12, end_offset=23)
    assert normalized(case) is not None
