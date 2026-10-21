import asyncio
import json
from dataclasses import asdict

import httpx
import pytest
from app.agents.accounting import call_metadata
from app.agents.contracts import InterviewerOutput
from app.agents.deepseek import AgentRole
from app.agents.services import evaluate_answer, phrase_question
from app.agents.telemetry import SmokeBudget, bounded_smoke
from app.assessment.objectives import Objective, validate_objective
from app.config import get_settings
from app.infrastructure.database import SessionLocal
from app.infrastructure.models import AgentAttempt, AgentCall
from app.roles.topics import topics_for
from sqlalchemy import delete, select, text


@pytest.mark.parametrize("topic_id", ["ml.llm-systems", "backend.api-design", "devops.linux"])
def test_empty_shell_rejected_but_concrete_normal_operation_allowed(topic_id):
    topic = topics_for(topic_id)[0]
    obj = Objective(topic_id, topic, "mechanism", "normal_operation", 0.55, "deepen", None)
    bad = f"Explain how {topic.name} works internally under normal operation?"
    assert "empty_technical_probe" in validate_objective(bad, obj, None)
    good = (
        f"During normal operation, how does {topic.name} handle "
        "two simultaneous requests to the same resource?"
    )
    assert "empty_technical_probe" not in validate_objective(good, obj, None)


def adapter_for(monkeypatch, handler, metered_adapter):
    monkeypatch.setenv("INTERVIEWFORGE_DEEPSEEK_API_KEY", "offline-synthetic-key")
    get_settings.cache_clear()
    return metered_adapter(httpx.MockTransport(handler))


@pytest.mark.parametrize("status", [400, 200])
def test_paid_attempt_records_failure_or_usage_without_repair(monkeypatch, metered_adapter, status):
    bodies = []

    async def handler(request):
        bodies.append(json.loads(request.content))
        return httpx.Response(
            status,
            json={
                "model": json.loads(request.content)["model"],
                "usage": {"prompt_tokens": 11, "completion_tokens": 4},
                "choices": [
                    {
                        "message": {
                            "content": json.dumps(
                                {"question": "How do retry keys prevent duplicate payments?"}
                            )
                        }
                    }
                ],
            },
        )

    adapter = adapter_for(monkeypatch, handler, metered_adapter)
    try:
        result = adapter.invoke(AgentRole.INTERVIEWER, "system", "context", InterviewerOutput, True)
        assert result.request_count == len(result.attempts) == len(bodies) == 1
        assert result.attempts[0].http_status == status
        if status == 200:
            assert result.attempts[0].prompt_tokens == result.prompt_tokens == 11
            assert result.attempts[0].schema_valid
        else:
            assert result.payload is None and result.attempts[0].prompt_tokens is None
    finally:
        adapter.close()


def test_smoke_stops_first_429_across_roles_without_retry(monkeypatch, metered_adapter):
    calls = []

    async def handler(request):
        calls.append(request)
        return httpx.Response(429)

    adapter = adapter_for(monkeypatch, handler, metered_adapter)
    budget = SmokeBudget()
    try:
        with bounded_smoke(budget):
            first = phrase_question(adapter, "How does a retry key prevent duplicate payments?")
            second = adapter.invoke(
                AgentRole.EVALUATOR, "system", "context", InterviewerOutput, False
            )
        assert first.http_status == 429 and first.request_count == 1
        assert budget.rate_limited and budget.requests == len(calls) == 1
        assert second.request_count == 0 and second.payload is None
    finally:
        adapter.close()


def test_smoke_five_requests_no_hidden_repair(monkeypatch, metered_adapter):
    calls = []

    async def handler(request):
        calls.append(request)
        return httpx.Response(400)

    adapter = adapter_for(monkeypatch, handler, metered_adapter)
    budget = SmokeBudget()
    try:
        with bounded_smoke(budget):
            results = [
                adapter.invoke(AgentRole.PLANNER, "s", "u", InterviewerOutput, True)
                for _ in range(8)
            ]
        assert budget.requests == len(calls) == 5
        assert sum(r.request_count for r in results) == 5
        assert all(len(r.attempts) <= 1 for r in results)
    finally:
        adapter.close()


def test_smoke_timeout_is_single_attempt(monkeypatch, metered_adapter):
    async def handler(request):
        await asyncio.sleep(2)
        return httpx.Response(200)

    adapter = adapter_for(monkeypatch, handler, metered_adapter)
    budget = SmokeBudget(seconds=0.5)
    try:
        with bounded_smoke(budget):
            with __import__("app.agents.deepseek", fromlist=["shared_deadline"]).shared_deadline(
                0.5
            ):
                result = phrase_question(
                    adapter, "How does the request key prevent a duplicate payment?"
                )
        assert result.payload is None and budget.requests <= 1
        assert result.request_count == len(result.attempts) == 1
    finally:
        adapter.close()


def test_attempt_ledger_cascades_and_has_no_candidate_content(monkeypatch, metered_adapter):
    async def handler(request):
        return httpx.Response(
            200,
            json={
                "choices": [
                    {"message": {"content": "How does a retry key prevent duplicate payments?"}}
                ]
            },
        )

    adapter = adapter_for(monkeypatch, handler, metered_adapter)
    try:
        result = phrase_question(adapter, "synthetic private context")
    finally:
        adapter.close()
    with SessionLocal() as db:
        db.execute(text("PRAGMA foreign_keys=ON"))
        call = AgentCall(
            agent_role="interviewer",
            model_id=result.model_id,
            outcome=result.outcome,
            **call_metadata(result),
        )
        db.add(call)
        db.commit()
        assert db.scalar(select(AgentAttempt)).ordinal == 1
        assert "synthetic private context" not in json.dumps(asdict(result.attempts[0]))
        assert call.prompt_version.startswith("interviewer.s4v1.")
        db.execute(delete(AgentCall).where(AgentCall.id == call.id))
        db.commit()
        assert db.scalar(select(AgentAttempt)) is None


def test_complete_evaluator_answer_and_rubric_preserved():
    captured = []

    class Capture:
        def invoke(self, role, system, user, output_type, strict_schema):
            from app.agents.deepseek import InvocationResult

            captured.append(user)
            return InvocationResult(None, "offline", "fallback", "capture", 0)

    answer = "begin " + "complete evidence " * 2000 + " unique final reconciliation"
    rubric = '[{"id":"criterion", "weight":1,"description":"Must reconcile earlier evidence"}]'
    evaluate_answer(
        Capture(),
        "Question?",
        answer,
        rubric,
        "open conflict",
        prior_evidence_context="earlier exact evidence",
    )
    assert captured[0].endswith(answer) and rubric in captured[0]
    assert "open conflict" in captured[0] and "earlier exact evidence" in captured[0]


def test_combined_reviewed_fallback_names_project_without_inventing_its_incident():
    from app.application.interviews import _objective_question, _question_validation
    from app.assessment.questions import get_questions
    from app.roles.catalog import get_active_roles

    for role in get_active_roles():
        for competency in role.competencies:
            reference = next(
                q for q in get_questions(role.id) if q.primary_competency_id == competency.id
            )
            for topic in competency.subtopics:
                for method in ["mechanism", "decision", "diagnosis", "validation"]:
                    obj = Objective(
                        competency.id, topic, method, "normal_operation", 0.55, "deepen", "p1"
                    )
                    wording = _objective_question(reference, obj, "Atlas").template
                    assert wording.startswith("For Atlas, imagine this situation: ")
                    assert not validate_objective(wording, obj, "Atlas")
                    assert _question_validation(wording, [], {"name": "Atlas", "technologies": []})[
                        0
                    ]
