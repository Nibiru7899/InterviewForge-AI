"""Integrated offline orchestration; authored judgments do not certify semantic accuracy."""

from collections import Counter
from copy import deepcopy

import pytest
from app.agents.contracts import EvaluatorOutput, InterviewerOutput
from app.agents.deepseek import AgentRole, InvocationResult
from app.infrastructure.crypto import decrypt_text
from app.infrastructure.database import SessionLocal
from app.infrastructure.models import AssessmentReport, CompetencyEvidence, InterviewTurn
from sqlalchemy import select

from tests.test_phase2_operations import post_job, setup, wait_ready


@pytest.mark.parametrize(
    "case",
    [
        "complete",
        "partial",
        "misconception",
        "missing",
        "ambiguous",
        "rejected_question",
        "retry_exhaustion",
    ],
)
def test_integrated_pipeline(client, monkeypatch, case):
    headers, sid, fake, _, _ = setup(client, monkeypatch, combined=True)
    original = fake.invoke

    def invoke(role, system, user, output_type, strict_schema):
        result = original(role, system, user, output_type, strict_schema)
        if role == AgentRole.EVALUATOR:
            if case == "retry_exhaustion":
                result.payload.criteria[0].quote = "invented quote absent from answer"
                return result
            payload = result.payload
            for index, criterion in enumerate(payload.criteria):
                if case in {"missing", "ambiguous"} or (case == "partial" and index == 0):
                    criterion.score = None
                    criterion.evidence_status = "ambiguous" if case == "ambiguous" else "unobserved"
                    if case != "ambiguous":
                        criterion.quote = ""
                        criterion.start_offset = criterion.end_offset = 0
                else:
                    criterion.evidence_status = (
                        "contradicted" if case == "misconception" else "supported"
                    )
                    criterion.score = 0.1 if case == "misconception" else 0.95
            if case in {"missing", "ambiguous"}:
                payload.reliability = 0
            return InvocationResult(
                EvaluatorOutput.model_validate(payload.model_dump()),
                "offline-fake",
                "success",
                None,
                0,
            )
        if role == AgentRole.INTERVIEWER and case == "rejected_question":
            return InvocationResult(
                InterviewerOutput(
                    question="How would a restaurant baseline improve the soup recipe?"
                ),
                "offline-fake",
                "success",
                None,
                0,
            )
        return result

    fake.invoke = invoke
    start = post_job(client, headers, sid, "start", "integrated-start")
    wait_ready(client, headers, sid, start)
    first = client.get(f"/api/sessions/{sid}/live", headers=headers).json()
    with SessionLocal() as db:
        turn = db.get(InterviewTurn, first["turn"]["id"])
        frozen = deepcopy(
            (turn.rubric_snapshot, turn.assessment_objective, decrypt_text(turn.encrypted_question))
        )
    answer = (
        "I would accept every malformed API request without checking its schema."
        if case == "misconception"
        else "I validate the API request schema and test invalid input "
        "against explicit error responses."
    )
    operation = post_job(client, headers, sid, "answer", "integrated-answer", answer)
    wait_ready(client, headers, sid, operation)
    counts = Counter(fake.calls)
    again = post_job(client, headers, sid, "answer", "integrated-answer", answer)
    assert again["id"] == operation["id"] and Counter(fake.calls) == counts
    live = client.get(f"/api/sessions/{sid}/live", headers=headers).json()
    assert live["turn"]["id"] != first["turn"]["id"]
    if case in {"missing", "ambiguous"}:
        assert "Some criteria need more evidence" in live["generation_message"]
    if case == "partial":
        # Two of three criteria observed: mastery updates with reduced confidence.
        assert "Some criteria need more evidence" not in (live["generation_message"] or "")
    if case == "retry_exhaustion":
        assert "Evaluator evidence failed validation" in live["generation_message"]
    if case == "rejected_question":
        assert live["generation_state"] == "standard_fallback"
        assert "not a validated AI follow-up" in live["generation_message"]
    wait_ready(client, headers, sid, post_job(client, headers, sid, "finish", "integrated-finish"))
    report = client.get(f"/api/sessions/{sid}/report", headers=headers)
    assert report.status_code == 200
    with SessionLocal() as db:
        turn = db.get(InterviewTurn, first["turn"]["id"])
        assert (
            turn.rubric_snapshot,
            turn.assessment_objective,
            decrypt_text(turn.encrypted_question),
        ) == frozen
        assert decrypt_text(turn.encrypted_answer) == answer
        aggregate = db.scalar(
            select(CompetencyEvidence).where(
                CompetencyEvidence.turn_id == turn.id,
                CompetencyEvidence.criterion_id == "aggregate",
            )
        )
        assert (aggregate is not None) == (
            case in {"complete", "partial", "misconception", "rejected_question"}
        )
        if aggregate and case == "partial":
            # Observed criteria only: confidence is scaled by the observed rubric weight.
            assert aggregate.reliability < 1.0
        if aggregate and case == "misconception":
            assert aggregate.score == pytest.approx(0.1)
        saved = db.scalar(select(AssessmentReport).where(AssessmentReport.session_id == sid))
        before = deepcopy(saved.facts)
    body = dict(
        role_id="backend-engineer",
        assessment_id=sid,
        weekly_minutes=180,
        idempotency_key="integrated-plan",
    )
    plan = client.post("/api/learning/plans", headers=headers, json=body)
    assert plan.status_code == 200, plan.text
    if case in {"partial", "missing", "ambiguous", "retry_exhaustion"}:
        assert not any(k["state"] == "supported_weakness" for k in plan.json()["knowledge"])
        assert not any(a["kind"] == "remediation" for a in plan.json()["actions"])
        assert report.json()["scoring"]["overall_score"] is None
    assert client.post("/api/learning/plans", headers=headers, json=body).json() == plan.json()
    assert (
        client.get(f"/api/learning/plans/{plan.json()['id']}", headers=headers).json()
        == plan.json()
    )
    with SessionLocal() as db:
        assert (
            db.scalar(select(AssessmentReport).where(AssessmentReport.session_id == sid)).facts
            == before
        )
    assert client.get(f"/api/sessions/{sid}/report", headers=headers).json() == report.json()
    assert set(fake.calls) == set(AgentRole)
    assert (
        fake.calls.count(AgentRole.PROFILE)
        == fake.calls.count(AgentRole.PLANNER)
        == fake.calls.count(AgentRole.REPORT)
        == 1
    )
    assert fake.calls.count(AgentRole.EVALUATOR) == (2 if case == "retry_exhaustion" else 1)
    assert len(fake.questions) >= 2 and fake.questions[-1]["project"]["name"] == "Atlas"
    assert fake.questions[-1]["previous_answer_excerpt"] == answer


@pytest.mark.parametrize(
    "reason,expected",
    [
        ("model_unavailable", "provider is unavailable"),
        ("budget_exhausted", "admission was denied"),
        ("does_not_test_selected_subtopic", "not a validated AI follow-up"),
    ],
)
def test_warning_categories(reason, expected):
    from app.application.interviews import _generation_message

    assert expected in _generation_message(reason, True)
