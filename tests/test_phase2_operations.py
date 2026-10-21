import ast
import asyncio
import json
import threading
import time
from collections import Counter
from contextlib import nullcontext
from dataclasses import replace

import httpx
import pytest
from app.agents.contracts import (
    CandidateProfileOutput,
    CriterionEvaluation,
    EvaluatorOutput,
    InterviewBlueprintOutput,
    InterviewerOutput,
    ProfileFact,
    ProfileProject,
    ReportOutput,
)
from app.agents.deepseek import AgentRole, InvocationResult
from app.agents.services import phrase_question
from app.application.operations import recover_interrupted_operations, run_operation
from app.config import get_settings
from app.infrastructure.crypto import decrypt_text
from app.infrastructure.database import SessionLocal
from app.infrastructure.models import (
    AgentCall,
    AssessmentSession,
    CompetencyEvidence,
    InterviewBlueprint,
    InterviewOperation,
    InterviewTurn,
    ResumeProfileCache,
    SessionCompetencyState,
)
from app.orchestration.workflow import WORKFLOW
from sqlalchemy import select

from tests.conftest import auth_header
from tests.test_objectives_revision import confirmed_resume, role_session


class OperationalAgents:
    def __init__(self):
        self.calls = []
        self.questions = []
        self.score = 0.95
        self.block_role = None
        self.entered = threading.Event()
        self.release = threading.Event()

    def invoke(self, role, system_prompt, user_prompt, output_type, strict_schema):
        self.calls.append(role)
        if role == self.block_role:
            self.entered.set()
            self.release.wait(timeout=2)
        if role == AgentRole.PROFILE:
            text, spans = user_prompt.split("Allowed spans: ")
            source_text = text.split("Redacted resume text:\n", 1)[1].rstrip("\n")
            records = ast.literal_eval(spans)
            record = next(
                item
                for item in records
                if "Atlas" in source_text[item["start_offset"] : item["end_offset"]]
            )
            quote = source_text[record["start_offset"] : record["end_offset"]]
            payload = CandidateProfileOutput(
                facts=[ProfileFact(kind="project", text=quote, span_ids=[record["id"]])],
                projects=[
                    ProfileProject(
                        name="Atlas",
                        technologies=["FastAPI", "PostgreSQL"],
                        span_ids=[record["id"]],
                    )
                ],
            )
        elif role == AgentRole.PLANNER:
            ids = ast.literal_eval(
                user_prompt.split("Competencies: ", 1)[1].split("\nProfile: ", 1)[0]
            )
            payload = InterviewBlueprintOutput(competency_ids=ids)
        elif role == AgentRole.INTERVIEWER:
            request = json.loads(user_prompt)
            self.questions.append(request)
            objective = request["assessment_objective"]
            topic = objective["subtopic"].lower()
            method = objective["evidence_objective"]
            from app.interviews.fallbacks import scenario_prompts

            reviewed = scenario_prompts(objective["subtopic_id"], topic)
            question = (
                reviewed[method]
                if reviewed
                else (
                    f"How would you test {topic} when concurrent requests "
                    "produce conflicting results?"
                )
            )
            if request["project"]:
                question = f"In {request['project']['name']}, {question[0].lower()}{question[1:]}"
            payload = InterviewerOutput(question=question)
        elif role == AgentRole.EVALUATOR:
            rubric = json.loads(user_prompt.split("\nRubric: ", 1)[1].split("\nAnswer: ", 1)[0])
            answer = user_prompt.split("\nAnswer: ", 1)[1]
            payload = EvaluatorOutput(
                criteria=[
                    CriterionEvaluation(
                        criterion_id=item["id"],
                        score=self.score,
                        start_offset=0,
                        end_offset=len(answer),
                        quote=answer,
                    )
                    for item in rubric
                ],
                reliability=1.0,
                answer_completeness=self.score,
            )
        else:
            payload = ReportOutput(
                narrative="Practice the areas with insufficient evidence using fresh examples."
            )
        return InvocationResult(payload, "offline-fake:free", "success", None, 0, 1, 10, 20)


def setup(client, monkeypatch, *, combined=False):
    headers = auth_header(client)
    fake = OperationalAgents()
    monkeypatch.setattr("app.application.profiles.get_agent_adapter", lambda: fake)
    monkeypatch.setattr("app.application.interviews.get_agent_adapter", lambda: fake)
    monkeypatch.setattr("app.application.reports.get_agent_adapter", lambda: fake)
    client.put("/api/consent", headers=headers, json={"hosted_processing": True})
    resume_id = confirmed_resume(client, headers)
    projects = client.get(f"/api/resumes/{resume_id}/projects", headers=headers).json()
    project_id = projects[0]["id"]
    assert (
        client.post(
            f"/api/resumes/{resume_id}/projects/{project_id}/confirm", headers=headers
        ).status_code
        == 200
    )
    payload = {"resume_id": resume_id, "role_id": "backend-engineer"}
    if combined:
        payload.update(mode="combined_adaptive", project_id=project_id)
    response = client.post("/api/sessions", headers=headers, json=payload)
    assert response.status_code == 201
    return headers, response.json()["id"], fake, resume_id, project_id


def wait_ready(client, headers, session_id, operation):
    for _ in range(100):
        value = client.get(
            f"/api/sessions/{session_id}/operations/{operation['id']}", headers=headers
        ).json()
        if value["status"] in {"ready", "failed"}:
            assert value["status"] == "ready", value
            return value
        time.sleep(0.01)
    pytest.fail("Offline operation did not finish")


@pytest.mark.parametrize("configured,outer,expected", [(10, None, 15), (45, None, 45), (45, 3, 3)])
def test_evaluator_validation_retries_share_configured_and_outer_deadline(
    client, monkeypatch, configured, outer, expected
):
    from app.agents.deepseek import deadline_seconds, shared_deadline
    from app.application.interviews import _evaluate_with_validation, _question_for_turn

    monkeypatch.setenv("INTERVIEWFORGE_MODEL_TIMEOUT_SECONDS", str(configured))
    get_settings.cache_clear()
    headers, sid, fake, _, _ = setup(client, monkeypatch)
    first = client.post(f"/api/sessions/{sid}/start", headers=headers).json()
    observed = []
    invoke = fake.invoke

    def bounded(role, *args, **kwargs):
        result = invoke(role, *args, **kwargs)
        if role == AgentRole.EVALUATOR:
            observed.append(deadline_seconds(role))
            if len(observed) == 1:
                time.sleep(0.03)
                invalid = result.payload.model_copy(
                    update={
                        "criteria": [
                            criterion.model_copy(update={"quote": "not present in the answer"})
                            for criterion in result.payload.criteria
                        ]
                    }
                )
                return replace(result, payload=invalid)
        return result

    monkeypatch.setattr(fake, "invoke", bounded)
    with SessionLocal() as db:
        session = db.get(AssessmentSession, sid)
        turn = db.get(InterviewTurn, first["turn"]["id"])
        question = _question_for_turn(session, turn)
        with shared_deadline(outer) if outer is not None else nullcontext():
            result = _evaluate_with_validation(
                db,
                session,
                turn,
                question,
                "I validate ownership before changing the resource.",
                json.dumps(turn.rubric_snapshot["rubric"]),
            )
        assert result is not None
    assert len(observed) == 2
    assert expected - 1 < observed[0] <= expected
    assert observed[1] < observed[0] - 0.02


def post_job(client, headers, sid, kind, key, answer=None):
    result = client.post(
        f"/api/sessions/{sid}/operations",
        headers=headers,
        json={"kind": kind, "idempotency_key": key, "answer": answer},
    )
    assert result.status_code == 202, result.text
    return result.json()


def test_operational_five_agents_cache_blueprint_and_independent_combined_scoring(
    client, monkeypatch
):
    headers, sid, fake, resume_id, _ = setup(client, monkeypatch, combined=True)
    assert set(WORKFLOW.nodes) - {"__start__"} == {role.value for role in AgentRole}
    start = post_job(client, headers, sid, "start", "start-combined")
    wait_ready(client, headers, sid, start)
    first = client.get(f"/api/sessions/{sid}/live", headers=headers).json()
    assert first["mode"] == "combined_adaptive" and first["question_budget"] == 12
    assert first["role_name"] == "Backend Engineer" and first["project_name"] == "Atlas"
    assert fake.questions[0]["project"]["name"] == "Atlas"
    answer = (
        "I validated the API contract using explicit request schemas and rejected invalid requests."
    )
    op = post_job(client, headers, sid, "answer", "answer-combined", answer)
    wait_ready(client, headers, sid, op)
    assert fake.questions[-1]["previous_answer_excerpt"] == answer
    with SessionLocal() as db:
        turns = list(
            db.scalars(
                select(InterviewTurn)
                .where(InterviewTurn.session_id == sid)
                .order_by(InterviewTurn.sequence)
            )
        )
        assert turns[0].rubric_snapshot["secondary_competencies"] == []
        changed = list(
            db.scalars(
                select(SessionCompetencyState).where(
                    SessionCompetencyState.session_id == sid,
                    SessionCompetencyState.evidence_count > 0,
                )
            )
        )
        assert len(changed) == 1 and changed[0].competency_id == turns[0].primary_competency_id
        assert turns[1].parent_turn_id == turns[0].id and turns[1].difficulty > turns[0].difficulty
        assert (
            db.scalar(select(InterviewBlueprint).where(InterviewBlueprint.session_id == sid)).source
            == "model"
        )
    # Re-scan and a second session reuse the same grounded profile; no extra Profile call.
    client.post(f"/api/resumes/{resume_id}/projects/extract", headers=headers)
    second_sid = role_session(client, headers, resume_id)
    wait_ready(
        client,
        headers,
        second_sid,
        post_job(client, headers, second_sid, "start", "second-session-start"),
    )
    finish = post_job(client, headers, sid, "finish", "finish-combined")
    wait_ready(client, headers, sid, finish)
    assert client.get(f"/api/sessions/{sid}/report", headers=headers).status_code == 200
    assert Counter(fake.calls) == {
        AgentRole.PROFILE: 1,
        AgentRole.PLANNER: 2,
        AgentRole.INTERVIEWER: 3,
        AgentRole.EVALUATOR: 1,
        AgentRole.REPORT: 1,
    }
    with SessionLocal() as db:
        call = db.scalar(select(AgentCall).where(AgentCall.agent_role == "evaluator"))
        assert call.latency_ms >= 0 and call.request_count == 1 and call.prompt_tokens == 10
        job = db.get(InterviewOperation, op["id"])
        assert job.latency_ms >= job.execution_ms >= 0
        cached = db.scalar(select(ResumeProfileCache))
        assert "Atlas" not in cached.encrypted_payload


@pytest.mark.parametrize("role_id", ["backend-engineer", "ai-ml-engineer", "devops-sre-engineer"])
def test_combined_authenticated_flow_for_each_role(client, monkeypatch, role_id):
    headers, _, fake, resume_id, project_id = setup(client, monkeypatch)
    response = client.post(
        "/api/sessions",
        headers=headers,
        json={
            "role_id": role_id,
            "resume_id": resume_id,
            "mode": "combined_adaptive",
            "project_id": project_id,
        },
    )
    assert response.status_code == 201
    sid = response.json()["id"]
    wait_ready(client, headers, sid, post_job(client, headers, sid, "start", "role-start"))
    seen = []
    for index in range(3):
        live = client.get(f"/api/sessions/{sid}/live", headers=headers).json()
        assert live["turn"] and live["turn"]["question"] not in seen
        seen.append(live["turn"]["question"])
        assert not {"mastery", "utility", "rubric", "uncertainty"} & live.keys()
        answer = (
            f"For example {index}, I isolate the relevant boundary, "
            "measure its behavior and test failure conditions."
        )
        wait_ready(
            client,
            headers,
            sid,
            post_job(client, headers, sid, "answer", f"role-answer-{index}", answer),
        )
    wait_ready(client, headers, sid, post_job(client, headers, sid, "finish", "role-finish"))
    report = client.get(f"/api/sessions/{sid}/report", headers=headers).json()
    assert report["role_id"] == role_id and report["mode"] == "combined_adaptive"
    assert report["competencies"] and all(
        not item["competency_id"].startswith("project.") for item in report["competencies"]
    )
    assert Counter(fake.calls)[AgentRole.PROFILE] == 1


def test_async_answer_is_durable_and_clock_stopped_before_evaluator(client, monkeypatch):
    headers, sid, fake, _, _ = setup(client, monkeypatch)
    wait_ready(client, headers, sid, post_job(client, headers, sid, "start", "start-durable"))
    fake.block_role = AgentRole.EVALUATOR
    answer = "Durable example: explicit schema validation rejects malformed requests."
    op = post_job(client, headers, sid, "answer", "durable-submission", answer)
    assert fake.entered.wait(timeout=1)
    try:
        with SessionLocal() as db:
            turn = db.scalar(
                select(InterviewTurn).where(
                    InterviewTurn.session_id == sid, InterviewTurn.sequence == 1
                )
            )
            assert turn.status == "answered" and decrypt_text(turn.encrypted_answer) == answer
            assert answer not in turn.encrypted_answer
            session = db.get(AssessmentSession, sid)
            assert session.active_started_at is None
        recovered = client.get(f"/api/sessions/{sid}/operations/current", headers=headers).json()
        assert recovered["id"] == op["id"] and recovered["status"] == "evaluating"
        retry = post_job(client, headers, sid, "answer", "durable-submission", answer)
        assert retry["id"] == op["id"]
        assert (
            client.post(
                f"/api/sessions/{sid}/operations",
                headers=headers,
                json={
                    "kind": "answer",
                    "idempotency_key": "different-submission",
                    "answer": answer,
                },
            ).status_code
            == 409
        )
        assert client.post(f"/api/sessions/{sid}/pause", headers=headers).status_code == 409
    finally:
        fake.release.set()
    wait_ready(client, headers, sid, op)
    assert Counter(fake.calls)[AgentRole.EVALUATOR] == 1
    wait_ready(
        client,
        headers,
        sid,
        post_job(client, headers, sid, "start", "restart-already-active"),
    )
    with SessionLocal() as db:
        assert db.get(AssessmentSession, sid).active_started_at is not None
        assert (
            len(list(db.scalars(select(InterviewTurn).where(InterviewTurn.session_id == sid)))) == 2
        )


def test_interrupted_answer_retry_ownership_and_privacy(client, monkeypatch):
    headers, sid, fake, _, _ = setup(client, monkeypatch)
    wait_ready(client, headers, sid, post_job(client, headers, sid, "start", "start-recover"))
    monkeypatch.setattr("app.api.routes.dispatch", lambda _: None)
    answer = "I inspect validation failures before checking request-handling logic."
    op = post_job(client, headers, sid, "answer", "restart-submission", answer)
    recover_interrupted_operations()
    stranger = auth_header(client, "stranger@example.com")
    assert (
        client.get(f"/api/sessions/{sid}/operations/{op['id']}", headers=stranger).status_code
        == 404
    )
    retry = client.post(f"/api/sessions/{sid}/operations/{op['id']}/retry", headers=headers)
    assert retry.status_code == 202
    run_operation(op["id"])
    run_operation(op["id"])  # Already completed: cannot evaluate twice.
    assert Counter(fake.calls)[AgentRole.EVALUATOR] == 1
    exported = client.get("/api/privacy/export", headers=headers).json()
    assert any(item["id"] == op["id"] for item in exported["operations"])
    assert (
        client.request(
            "DELETE",
            "/api/privacy/account",
            headers=headers,
            json={"password": "secure-password-123"},
        ).status_code
        == 204
    )
    with SessionLocal() as db:
        assert db.scalar(select(InterviewOperation)) is None
        assert db.scalar(select(ResumeProfileCache)) is None


def test_combined_requires_owned_confirmed_project_and_role(client, monkeypatch):
    headers, _, _, resume_id, project_id = setup(client, monkeypatch)
    base = {"resume_id": resume_id, "mode": "combined_adaptive"}
    for extra in ({"project_id": project_id}, {"role_id": "backend-engineer"}):
        assert (
            client.post("/api/sessions", headers=headers, json={**base, **extra}).status_code == 422
        )
    stranger = auth_header(client, "other@example.com")
    other_resume = confirmed_resume(client, stranger)
    assert (
        client.post(
            "/api/sessions",
            headers=stranger,
            json={
                "resume_id": other_resume,
                "mode": "combined_adaptive",
                "role_id": "backend-engineer",
                "project_id": project_id,
            },
        ).status_code
        == 404
    )


def test_generation_interrupt_after_evaluation_retry_does_not_rescore(client, monkeypatch):
    from app.application import interviews

    headers, sid, fake, _, _ = setup(client, monkeypatch)
    wait_ready(
        client, headers, sid, post_job(client, headers, sid, "start", "start-crash-after-eval")
    )
    original = interviews.generate_question
    monkeypatch.setattr(
        interviews,
        "generate_question",
        lambda *args: (_ for _ in ()).throw(RuntimeError("simulated restart")),
    )
    answer = "I validated the request schema and used independent contract tests."
    operation = post_job(client, headers, sid, "answer", "crash-after-evaluation", answer)
    for _ in range(100):
        state = client.get(
            f"/api/sessions/{sid}/operations/{operation['id']}", headers=headers
        ).json()
        if state["status"] == "failed":
            break
        time.sleep(0.01)
    assert state["status"] == "failed"
    with SessionLocal() as db:
        before = list(
            db.scalars(select(CompetencyEvidence).where(CompetencyEvidence.session_id == sid))
        )
        assert before
        turn = db.scalar(select(InterviewTurn).where(InterviewTurn.session_id == sid))
        assert turn.status == "evaluated"
    monkeypatch.setattr(interviews, "generate_question", original)
    response = client.post(
        f"/api/sessions/{sid}/operations/{operation['id']}/retry", headers=headers
    )
    assert response.status_code == 202
    wait_ready(client, headers, sid, operation)
    assert Counter(fake.calls)[AgentRole.EVALUATOR] == 1
    with SessionLocal() as db:
        after = list(
            db.scalars(select(CompetencyEvidence).where(CompetencyEvidence.session_id == sid))
        )
        assert {item.id for item in after} == {item.id for item in before}


def test_cached_profile_rejects_invented_facts_and_invalid_blueprint(client, monkeypatch):
    headers, sid, fake, _, _ = setup(client, monkeypatch)
    from app.application.profiles import confirmed_profile
    from app.infrastructure.models import ResumeVersion, User

    original = fake.invoke

    def invalid(role, system_prompt, user_prompt, output_type, strict_schema):
        if role == AgentRole.PROFILE:
            allowed = ast.literal_eval(user_prompt.split("Allowed spans: ")[1])
            payload = CandidateProfileOutput(
                facts=[
                    ProfileFact(
                        kind="claim",
                        text="Fabricated Kubernetes ownership",
                        span_ids=[allowed[0]["id"]],
                    )
                ]
            )
        elif role == AgentRole.PLANNER:
            payload = InterviewBlueprintOutput(competency_ids=["invented.skill"])
        else:
            return original(role, system_prompt, user_prompt, output_type, strict_schema)
        return InvocationResult(payload, "fake:free", "success", None, 0, 1)

    fake.invoke = invalid
    with SessionLocal() as db:
        session = db.get(AssessmentSession, sid)
        user = db.get(User, session.user_id)
        version = db.get(ResumeVersion, session.resume_version_id)
        profile, source = confirmed_profile(db, user, version, refresh=True)
        assert source == "deterministic" and "Fabricated" not in profile.model_dump_json()
        db.commit()
    wait_ready(
        client, headers, sid, post_job(client, headers, sid, "start", "invalid-initial-blueprint")
    )
    with SessionLocal() as db:
        blueprint = db.scalar(
            select(InterviewBlueprint).where(InterviewBlueprint.session_id == sid)
        )
        assert blueprint.source == "deterministic" and "invented" not in decrypt_text(
            blueprint.encrypted_payload
        )


@pytest.mark.parametrize("role", list(AgentRole))
def test_every_operational_node_has_safe_failure_and_measured_latency(role):
    from app.orchestration.workflow import run_agent

    class Failed:
        def invoke(self, *args):
            return InvocationResult(None, "fake:free", "fallback", "rate_limited", None, 2)

    result = run_agent(
        Failed(), role, "approved instructions", "untrusted context", CandidateProfileOutput, False
    )
    assert result.failure_code == "rate_limited" and result.payload is None
    assert result.request_count == 2 and result.latency_ms >= 0


def test_slow_fake_provider_cannot_block_graph_and_returns_no_late_payload(monkeypatch):
    monkeypatch.setattr("app.orchestration.workflow.deadline_seconds", lambda _: 0.03)

    class Slow:
        def invoke(self, *args):
            time.sleep(0.15)
            return InvocationResult(
                InterviewerOutput(question="Late question?"), "fake", "success", None, 0
            )

    started = time.perf_counter()
    result = phrase_question(Slow(), "Explain the mechanism?")
    assert time.perf_counter() - started < 0.12
    assert result.payload is None and result.failure_code == "timeout"
    assert 20 <= result.latency_ms < 120


def test_deepseek_reuses_connection_client_without_automatic_retries(monkeypatch, metered_adapter):
    monkeypatch.setenv("INTERVIEWFORGE_DEEPSEEK_API_KEY", "offline-not-a-real-key")
    get_settings.cache_clear()
    calls = []

    async def transport(request):
        calls.append(request)
        if len(calls) == 1:
            return httpx.Response(400)
        return httpx.Response(200, json={"choices": [{"message": {"content": "malformed"}}]})

    adapter = metered_adapter(httpx.MockTransport(transport))
    try:
        result = adapter.invoke(
            AgentRole.PLANNER, "plan", "context", InterviewBlueprintOutput, True
        )
        assert result.failure_code == "provider_rejected" and result.request_count == 1
        assert len(calls) == 1
    finally:
        adapter.close()


@pytest.mark.parametrize("content", [None, [], "Explain the ownership boundary?"])
def test_deepseek_null_usage_and_non_text_content_are_safe(monkeypatch, content, metered_adapter):
    monkeypatch.setenv("INTERVIEWFORGE_DEEPSEEK_API_KEY", "offline-not-a-real-key")
    get_settings.cache_clear()

    async def transport(request):
        return httpx.Response(
            200,
            json={
                "model": json.loads(request.content)["model"],
                "usage": None,
                "choices": [{"message": {"content": content}}],
            },
        )

    adapter = metered_adapter(httpx.MockTransport(transport))
    try:
        result = adapter.invoke(
            AgentRole.INTERVIEWER, "one question", "context", InterviewerOutput, False
        )
        assert result.model_id and result.returned_model_id == result.model_id
        assert result.prompt_tokens is None
        assert result.failure_code == "invalid_output" and result.payload is None
    finally:
        adapter.close()


def test_deepseek_single_paid_attempt_uses_one_total_deadline(monkeypatch, metered_adapter):
    monkeypatch.setenv("INTERVIEWFORGE_DEEPSEEK_API_KEY", "offline-not-a-real-key")
    get_settings.cache_clear()
    calls = []
    monkeypatch.setattr("app.agents.deepseek.deadline_seconds", lambda _: 0.5)

    async def slow_transport(request):
        calls.append(request)
        await asyncio.sleep(2)
        return httpx.Response(503)

    adapter = metered_adapter(httpx.MockTransport(slow_transport))
    try:
        started = time.perf_counter()
        result = adapter.invoke(
            AgentRole.INTERVIEWER, "one question", "context", InterviewerOutput, False
        )
        assert time.perf_counter() - started < 1.5
        assert result.failure_code == "timeout"
        assert result.http_status is None and result.request_count == 1
    finally:
        adapter.close()


@pytest.mark.parametrize("role", [AgentRole.PROFILE, AgentRole.REPORT])
def test_replacement_models_disable_reasoning_and_include_json_contract(
    monkeypatch, role, metered_adapter
):
    monkeypatch.setenv("INTERVIEWFORGE_DEEPSEEK_API_KEY", "offline-not-a-real-key")
    monkeypatch.setenv(f"INTERVIEWFORGE_MODEL_{role.value.upper()}", "deepseek-flash")
    get_settings.cache_clear()
    calls = []

    async def transport(request):
        calls.append(json.loads(request.content))
        return httpx.Response(200, json={"choices": [{"message": {"content": "{}"}}]})

    adapter = metered_adapter(httpx.MockTransport(transport))
    try:
        result = adapter.invoke(role, "extract", "synthetic", CandidateProfileOutput, False)
        assert result.outcome == "success"
        assert calls[0]["thinking"] == {"type": "disabled"}
        assert '"properties"' in calls[0]["messages"][0]["content"]
    finally:
        adapter.close()
