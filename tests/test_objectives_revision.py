import io
import json

import pytest
from app.agents.contracts import CriterionEvaluation, EvaluatorOutput, InterviewerOutput
from app.agents.deepseek import AgentRole, InvocationResult
from app.application.interviews import _question_for_turn, _question_validation
from app.assessment.objectives import (
    Objective,
    familiarity_for,
    select_objective,
    validate_objective,
)
from app.assessment.questions import get_questions
from app.infrastructure.crypto import decrypt_text
from app.infrastructure.database import SessionLocal
from app.infrastructure.models import (
    AssessmentSession,
    CompetencyEvidence,
    InterviewTurn,
    ResumeSpan,
    RevisionAttempt,
    SessionCompetencyState,
)
from app.roles.catalog import get_role
from docx import Document
from pydantic import BaseModel
from sqlalchemy import select

from tests.conftest import auth_header


def test_rejected_hosted_objective_preserves_failure_when_fallback_search_continues(
    client, monkeypatch
):
    headers = auth_header(client)
    resume_id = confirmed_resume(client, headers)
    session_id = role_session(client, headers, resume_id)
    attempts = []

    def wording(*args):
        hosted = args[6]
        attempts.append(hosted)
        if len(attempts) == 1:
            return (
                args[2].template,
                "deterministic_adaptive_fallback",
                "synthetic-hash",
                {"valid": False},
                "does_not_test_selected_subtopic",
            )
        return (
            args[2].template,
            "deterministic_adaptive_fallback",
            "synthetic-hash",
            {"valid": True},
            "hosted_disabled",
        )

    client.put("/api/consent", headers=headers, json={"hosted_processing": True})
    monkeypatch.setattr("app.application.interviews._dynamic_wording", wording)
    response = client.post(f"/api/sessions/{session_id}/start", headers=headers)
    assert response.status_code == 200
    assert attempts == [True, False]
    assert (
        response.json()["generation_message"] == "The AI question failed validation. "
        "This is a saved offline question, not a validated AI follow-up."
    )
    with SessionLocal() as db:
        turn = db.scalar(select(InterviewTurn).where(InterviewTurn.session_id == session_id))
        assert turn.fallback_reason == "does_not_test_selected_subtopic"


def state(competency="backend.api-design", importance=1.0, **kwargs):
    return SessionCompetencyState(
        session_id="s",
        competency_id=competency,
        role_importance=importance,
        mastery=kwargs.pop("mastery", 0.5),
        uncertainty=kwargs.pop("uncertainty", 1.0),
        evidence_count=kwargs.pop("evidence_count", 0),
        independent_evidence_count=0,
        contradiction_count=0,
        completed=False,
        familiarity=kwargs.pop("familiarity", {}),
        **kwargs,
    )


def test_familiarity_has_exact_resume_spans_and_does_not_change_mastery():
    role = get_role("backend-engineer")
    text = "Implemented FastAPI and PostgreSQL."
    span = ResumeSpan(id="span-1", start_offset=0, end_offset=len(text))
    signals = familiarity_for(role.competencies[2].subtopics, [span], text)
    assert signals["backend.databases.indexes"]["source_span_ids"] == ["span-1"]
    assert signals["backend.databases.transactions"]["mention_count"] == 0
    skill = state(familiarity=signals)
    assert skill.mastery == 0.5 and skill.uncertainty == 1.0


def test_coverage_preference_reallocates_as_evidence_need_falls():
    known = state(
        familiarity={
            topic.id: {"mentioned_in_resume": True}
            for topic in get_role("backend-engineer").competencies[1].subtopics
        }
    )
    unknown = state("backend.python")
    _, first, _ = select_objective(
        "backend-engineer",
        [known, unknown],
        [],
        None,
        None,
        "switch_competency",
        None,
        "optimized_adaptive",
    )
    assert first["mentioned_group_share"] == 0.7
    known.uncertainty = 0.1
    _, later, _ = select_objective(
        "backend-engineer",
        [known, unknown],
        [],
        None,
        None,
        "switch_competency",
        None,
        "optimized_adaptive",
    )
    assert later["unmentioned_group_share"] > 0.8


def test_single_coverage_group_receives_full_allocation():
    _, breakdown, _ = select_objective(
        "backend-engineer",
        [state()],
        [],
        None,
        None,
        "switch_competency",
        None,
        "optimized_adaptive",
    )
    assert breakdown["unmentioned_group_share"] == 1


def test_advanced_objectives_need_demonstrated_prerequisites():
    prerequisite = state("backend.python", mastery=0.3, uncertainty=0.6, evidence_count=1)
    advanced = state("backend.async", mastery=0.8, evidence_count=1)
    obj, _, excluded = select_objective(
        "backend-engineer",
        [prerequisite, advanced],
        [],
        None,
        "backend.async",
        "increase_difficulty",
        0.8,
        "optimized_adaptive",
    )
    assert obj.difficulty <= 0.35 and obj.method == "mechanism"
    assert obj.competency_id == "backend.python" and obj.intent == "prerequisite_check"
    prerequisite.mastery = 0.7
    obj, _, _ = select_objective(
        "backend-engineer",
        [prerequisite, advanced],
        [],
        None,
        "backend.async",
        "increase_difficulty",
        0.8,
        "optimized_adaptive",
    )
    assert obj.difficulty == 0.8


def test_catalog_exhaustion_does_not_exhaust_objectives():
    historical = [
        InterviewTurn(session_id="s", question_id=q.id) for q in get_questions("backend-engineer")
    ]
    obj, _, _ = select_objective(
        "backend-engineer",
        [state()],
        historical,
        None,
        None,
        "switch_competency",
        None,
        "optimized_adaptive",
    )
    assert obj is not None


def test_signatures_do_not_change_with_wording_difficulty_or_intent():
    topic = get_role("backend-engineer").competencies[1].subtopics[0]
    a = Objective(
        "backend.api-design", topic, "mechanism", "normal_operation", 0.35, "verify_gap", None
    )
    b = Objective("backend.api-design", topic, "mechanism", "normal_operation", 0.8, "deepen", None)
    assert a.signature == b.signature and a.evidence_family == b.evidence_family
    different = Objective(
        "backend.api-design", topic, "diagnosis", "edge_case", 0.8, "deepen", None
    )
    assert different.signature != a.signature


def test_previous_session_signature_blocks_same_scenario_but_allows_other_objectives():
    first, _, _ = select_objective(
        "backend-engineer",
        [state()],
        [],
        None,
        None,
        "switch_competency",
        None,
        "optimized_adaptive",
    )
    history = [InterviewTurn(session_id="older", question_signature=first.signature)]
    next_obj, _, _ = select_objective(
        "backend-engineer",
        [state()],
        history,
        None,
        None,
        "switch_competency",
        None,
        "optimized_adaptive",
    )
    assert next_obj.signature != first.signature


def test_wording_validation_checks_full_history_and_paraphrases():
    old = "How would you diagnose API contract failures during a sudden traffic increase?"
    history = [old] + [f"Distinct question number {i} about another topic?" for i in range(8)]
    valid, reasons = _question_validation(
        "Describe how you would diagnose API contract failures during a sudden traffic increase?",
        history,
        None,
    )
    assert not valid and "repeats_previous_question" in reasons


def test_merely_mentioning_an_api_is_not_enough_to_test_contracts():
    obj = Objective(
        "backend.api-design",
        get_role("backend-engineer").competencies[1].subtopics[0],
        "mechanism",
        "normal_operation",
        0.35,
        "switch_competency",
        None,
    )
    assert validate_objective("How does an API work?", obj, None)
    assert validate_objective(
        "How would you explain the API mechanism using one concrete example?", obj, None
    )
    assert not validate_objective(
        "How do API contracts define request validation and compatible responses?", obj, None
    )


class ScriptedAgents:
    def __init__(self, score=None, contradictions=None):
        self.requests = []
        self.score = score
        self.contradictions = contradictions or []

    def invoke(
        self,
        role: AgentRole,
        system_prompt: str,
        user_prompt: str,
        output_type: type[BaseModel],
        strict_schema: bool,
    ):
        if role == AgentRole.INTERVIEWER:
            request = json.loads(user_prompt)
            self.requests.append(request)
            objective = request["assessment_objective"]
            topic = objective["subtopic"].lower()
            if request["project"]:
                topic = {
                    "project.ownership": "your personal contribution",
                    "project.architecture": "component and data flow",
                    "project.technical-depth": "core technology implementation",
                    "project.decisions": "the key design decision",
                    "project.debugging": "failure diagnosis",
                    "project.validation": "outcome validation",
                }[request["competency_id"]]
            scenario = objective["scenario"].replace("_", " ")
            method = objective["evidence_objective"]
            wording = {
                "mechanism": f"Explain how {topic} works internally under {scenario}?",
                "decision": f"Why choose a {topic} approach over an alternative under {scenario}?",
                "diagnosis": f"How would you diagnose incorrect {topic} behavior under {scenario}?",
                "validation": f"How would you verify {topic} results under {scenario}?",
            }[method]
            if not request["project"]:
                from app.interviews.fallbacks import scenario_prompts

                reviewed = scenario_prompts(objective["subtopic_id"], topic)
                if reviewed:
                    wording = reviewed[method]
            if request["project"]:
                wording = f"In {request['project']['name']}, {wording[0].lower()}{wording[1:]}"
                from app.application.interviews import _objective_question
                from app.roles.topics import Topic

                reviewed_objective = Objective(
                    request["competency_id"],
                    Topic(
                        objective["subtopic_id"],
                        objective["subtopic"],
                        (),
                        objective["expected_evidence"],
                    ),
                    method,
                    objective["scenario"],
                    request["target_difficulty"],
                    request["intent"],
                    objective.get("project_ref"),
                )
                wording = _objective_question(
                    get_questions("backend-engineer")[0],
                    reviewed_objective,
                    request["project"]["name"],
                    request["project"],
                ).template
            return InvocationResult(
                InterviewerOutput(question=wording), "fake-free", "success", None, 1
            )
        if role == AgentRole.EVALUATOR and self.score is not None:
            rubric = json.loads(user_prompt.split("\nRubric: ", 1)[1].split("\nAnswer: ", 1)[0])
            answer = user_prompt.split("\nAnswer: ", 1)[1]
            prior = json.loads(
                user_prompt.split("Prior criterion evidence: ", 1)[1].split("\nQuestion:", 1)[0]
            )
            evaluation = EvaluatorOutput(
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
                contradiction_signals=self.contradictions,
                diagnostics=[
                    {
                        "kind": "contradiction",
                        "criterion_id": item["criterion_id"],
                        "earlier_evidence_id": item["evidence_id"],
                        "start_offset": 0,
                        "end_offset": len(answer),
                        "quote": answer,
                    }
                    for item in prior[:1]
                ]
                if self.contradictions
                else [],
            )
            return InvocationResult(evaluation, "fake-free", "success", None, 1)
        return InvocationResult(None, "fake-free", "fallback", "offline-test", 1)


def confirmed_resume(client, headers):
    document = Document()
    document.add_paragraph("Projects")
    document.add_paragraph("Atlas | FastAPI, PostgreSQL")
    document.add_paragraph("Implemented API contracts and transactions with validation tests.")
    content = io.BytesIO()
    document.save(content)
    uploaded = client.post(
        "/api/resumes",
        headers=headers,
        files={
            "file": (
                "fixture.docx",
                content.getvalue(),
                "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
            )
        },
    ).json()
    response = client.post(
        f"/api/resumes/{uploaded['id']}/confirm",
        headers=headers,
        json={"corrected_redacted_text": uploaded["redacted_text"]},
    )
    assert response.status_code == 200
    return uploaded["id"]


def role_session(client, headers, resume_id):
    response = client.post(
        "/api/sessions",
        headers=headers,
        json={"role_id": "backend-engineer", "resume_id": resume_id},
    )
    assert response.status_code == 201
    return response.json()["id"]


def test_hosted_generation_is_fresh_and_uses_an_immutable_snapshot(client, monkeypatch):
    headers = auth_header(client)
    resume_id = confirmed_resume(client, headers)
    agents = ScriptedAgents()
    monkeypatch.setattr("app.application.interviews.get_agent_adapter", lambda: agents)
    client.put(
        "/api/consent", headers=headers, json={"hosted_processing": True, "long_term_memory": False}
    )
    session_id = role_session(client, headers, resume_id)
    live = client.post(f"/api/sessions/{session_id}/start", headers=headers).json()
    assert live["generation_state"] == "dynamic"
    assert "rubric" not in json.dumps(live) and "mastery" not in json.dumps(live)
    with SessionLocal() as db:
        turn = db.get(InterviewTurn, live["turn"]["id"])
        original = _question_for_turn(db.get(AssessmentSession, session_id), turn)
        assert turn.question_id.startswith("generated.")
        assert turn.reference_question_id in {q.id for q in get_questions("backend-engineer")}
        assert original.template == ""  # no candidate-specific plaintext in snapshots
        assert decrypt_text(turn.encrypted_question) == live["turn"]["question"]
        assert original.id == turn.question_id and original.rubric
        with monkeypatch.context() as snapshot_patch:
            snapshot_patch.setattr(
                "app.application.interviews._questions_for_session", lambda _: ()
            )
            assert _question_for_turn(db.get(AssessmentSession, session_id), turn) == original
    answer = "I validated the API contracts before invoking the transaction boundary."
    client.post(
        f"/api/sessions/{session_id}/answers",
        headers=headers,
        json={"answer": answer, "idempotency_key": "fixture-answer-1"},
    )
    assert agents.requests[-1]["previous_answer_excerpt"] == answer


@pytest.mark.parametrize("mode", ["adaptive_role", "project_deep_dive"])
def test_complete_offline_interview_is_fresh_recoverable_and_budgeted(client, mode):
    from app.assessment.objectives import repeats

    headers = auth_header(client)
    resume_id = confirmed_resume(client, headers)
    payload = {"resume_id": resume_id, "mode": mode}
    if mode == "adaptive_role":
        payload["role_id"] = "backend-engineer"
    else:
        projects = client.get(f"/api/resumes/{resume_id}/projects", headers=headers).json()
        assert projects
        project = projects[0]
        confirmed = client.post(
            f"/api/resumes/{resume_id}/projects/{project['id']}/confirm", headers=headers
        )
        assert confirmed.status_code == 200
        payload["project_id"] = project["id"]
    created = client.post("/api/sessions", headers=headers, json=payload)
    assert created.status_code == 201
    session_id = created.json()["id"]
    live = client.post(f"/api/sessions/{session_id}/start", headers=headers).json()
    seen = []
    for number in range(live["question_budget"]):
        assert live["status"] == "active" and live["turn"]
        wording = live["turn"]["question"]
        assert not any(repeats(wording, old) for old in seen)
        seen.append(wording)
        if mode == "project_deep_dive":
            assert project["name"] in wording and live["role_name"] is None
        recovered = client.get(f"/api/sessions/{session_id}/live", headers=headers).json()
        assert recovered["turn"] == live["turn"]
        answer_payload = {
            "answer": "Stored offline answer.",
            "idempotency_key": f"offline-answer-{number}",
        }
        response = client.post(
            f"/api/sessions/{session_id}/answers", headers=headers, json=answer_payload
        )
        assert response.status_code == 200
        live = response.json()
        retry = client.post(
            f"/api/sessions/{session_id}/answers", headers=headers, json=answer_payload
        )
        assert retry.json()["turn"] == live["turn"]
    assert live["status"] == "completed"
    assert live["stopping_reason"] == "question_budget_exhausted"
    report = client.get(f"/api/sessions/{session_id}/report", headers=headers)
    assert report.status_code == 200
    assert all(
        item["status"] in {"not_assessed", "answered_evaluation_unavailable"}
        for item in report.json()["competencies"]
    )
    assert any(
        item["status"] == "answered_evaluation_unavailable"
        for item in report.json()["competencies"]
    )
    with SessionLocal() as db:
        session = db.get(AssessmentSession, session_id)
        assert session.active_started_at is None
    assert len(
        client.get(f"/api/revision/questions?session_id={session_id}", headers=headers).json()
    ) == len(seen)


def test_invalid_generation_and_exhausted_fallbacks_finish_safely(client, monkeypatch):
    headers = auth_header(client)
    resume_id = confirmed_resume(client, headers)
    agents = ScriptedAgents()
    monkeypatch.setattr("app.application.interviews.get_agent_adapter", lambda: agents)
    monkeypatch.setattr(
        "app.application.interviews._question_validation",
        lambda *args: (False, ["invalid_test_wording"]),
    )
    client.put(
        "/api/consent", headers=headers, json={"hosted_processing": True, "long_term_memory": False}
    )
    session_id = role_session(client, headers, resume_id)
    response = client.post(f"/api/sessions/{session_id}/start", headers=headers)
    assert response.status_code == 200
    assert response.json()["status"] == "completed" and response.json()["turn"] is None
    assert response.json()["stopping_reason"] == "no_valid_fresh_question"
    # One attempt plus two corrective retries; later objectives never call the provider.
    assert len(agents.requests) == 3


def test_hosted_project_questions_use_selected_facts_and_prior_evidence(client, monkeypatch):
    headers = auth_header(client)
    resume_id = confirmed_resume(client, headers)
    project = client.get(f"/api/resumes/{resume_id}/projects", headers=headers).json()[0]
    assert (
        client.post(
            f"/api/resumes/{resume_id}/projects/{project['id']}/confirm", headers=headers
        ).status_code
        == 200
    )
    client.put(
        "/api/consent", headers=headers, json={"hosted_processing": True, "long_term_memory": False}
    )
    agents = ScriptedAgents(0.95)
    monkeypatch.setattr("app.application.interviews.get_agent_adapter", lambda: agents)
    response = client.post(
        "/api/sessions",
        headers=headers,
        json={"resume_id": resume_id, "mode": "project_deep_dive", "project_id": project["id"]},
    )
    assert response.status_code == 201
    session_id = response.json()["id"]
    first = client.post(f"/api/sessions/{session_id}/start", headers=headers).json()
    assert first["generation_state"] == "dynamic" and first["role_name"] is None
    assert project["name"] in first["turn"]["question"]
    answer = "I separated input validation from transaction execution and measured the boundary."
    next_response = client.post(
        f"/api/sessions/{session_id}/answers",
        headers=headers,
        json={"answer": answer, "idempotency_key": "project-answer-1"},
    )
    assert (
        next_response.status_code == 200 and next_response.json()["generation_state"] == "dynamic"
    )
    request = agents.requests[-1]
    assert request["project"]["name"] == project["name"]
    assert request["project"]["source_span_ids"] == project["source_span_ids"]
    assert request["previous_evidence"] == [answer]
    assert request["intent"] == "increase_difficulty"
    assert request["confirmed_resume_claims"] == []  # unrelated role/resume context is excluded


def test_cross_session_history_is_passed_to_generation_but_other_users_are_excluded(
    client, monkeypatch
):
    headers = auth_header(client)
    resume_id = confirmed_resume(client, headers)
    first = role_session(client, headers, resume_id)
    first_live = client.post(f"/api/sessions/{first}/start", headers=headers).json()
    other = auth_header(client, "other@example.com")
    other_resume = confirmed_resume(client, other)
    other_session = role_session(client, other, other_resume)
    client.post(f"/api/sessions/{other_session}/start", headers=other)
    agents = ScriptedAgents()
    monkeypatch.setattr("app.application.interviews.get_agent_adapter", lambda: agents)
    client.put(
        "/api/consent", headers=headers, json={"hosted_processing": True, "long_term_memory": False}
    )
    second = role_session(client, headers, resume_id)
    live = client.post(f"/api/sessions/{second}/start", headers=headers).json()
    assert agents.requests[0]["previous_questions"] == [first_live["turn"]["question"]]
    assert live["turn"]["question"] != first_live["turn"]["question"]


def test_revision_bookmarks_attempts_and_export_never_mutate_original_assessment(client):
    headers = auth_header(client)
    resume_id = confirmed_resume(client, headers)
    session_id = role_session(client, headers, resume_id)
    live = client.post(f"/api/sessions/{session_id}/start", headers=headers).json()
    turn_id = live["turn"]["id"]
    assert (
        client.post(
            f"/api/revision/questions/{turn_id}/attempts",
            headers=headers,
            json={"answer": "Practice", "idempotency_key": "practice-001"},
        ).status_code
        == 409
    )
    client.post(
        f"/api/sessions/{session_id}/answers",
        headers=headers,
        json={"answer": "Original candidate answer.", "idempotency_key": "original-001"},
    )
    client.post(f"/api/sessions/{session_id}/finish", headers=headers)
    before = client.get(f"/api/sessions/{session_id}/report", headers=headers).json()
    assert (
        client.patch(
            f"/api/revision/questions/{turn_id}", headers=headers, json={"bookmarked": True}
        ).status_code
        == 200
    )
    attempt = {"answer": "A more careful practice answer.", "idempotency_key": "practice-001"}
    for _ in range(2):
        response = client.post(
            f"/api/revision/questions/{turn_id}/attempts", headers=headers, json=attempt
        )
        assert response.status_code == 200 and len(response.json()["attempts"]) == 1
    assert client.get(f"/api/sessions/{session_id}/report", headers=headers).json() == before
    restored = client.get(f"/api/revision/questions/{turn_id}", headers=headers).json()
    assert restored["answer"] == "Original candidate answer."
    assert restored["evaluation_status"] == "insufficient_evidence"
    bookmarked = client.get("/api/revision/questions?bookmarked=true", headers=headers).json()
    assert len(bookmarked) == 1
    exported = client.get("/api/privacy/export", headers=headers).json()
    assert len(exported["revision_attempts"]) == 1
    assert exported["revision_bookmarks"] == [turn_id]
    with SessionLocal() as db:
        stored = db.scalar(select(RevisionAttempt))
        assert "careful practice" not in stored.encrypted_answer
        assert decrypt_text(stored.encrypted_answer) == attempt["answer"]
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
        assert db.scalar(select(RevisionAttempt)) is None


def test_revision_ownership_and_filters(client):
    headers = auth_header(client)
    resume_id = confirmed_resume(client, headers)
    session_id = role_session(client, headers, resume_id)
    live = client.post(f"/api/sessions/{session_id}/start", headers=headers).json()
    turn_id = live["turn"]["id"]
    other = auth_header(client, "different@example.com")
    assert client.get(f"/api/revision/questions/{turn_id}", headers=other).status_code == 404
    assert (
        client.patch(
            f"/api/revision/questions/{turn_id}", headers=other, json={"bookmarked": True}
        ).status_code
        == 404
    )
    assert client.get("/api/revision/questions", headers=other).json() == []
    assert client.get("/api/revision/questions", headers={}).status_code == 401
    assert (
        client.get(
            f"/api/revision/questions?session_id={session_id}&role_id=backend-engineer",
            headers=headers,
        ).json()[0]["turn_id"]
        == turn_id
    )
    assert client.get("/api/revision/questions?since=2099-01-01", headers=headers).json() == []
    assert (
        client.get("/api/revision/questions?role_id=ai-ml-engineer", headers=headers).json() == []
    )


def test_historical_question_ids_remain_loadable():
    reference = get_questions("backend-engineer")[0]
    session = AssessmentSession(role_id="backend-engineer", mode="adaptive_role")
    turn = InterviewTurn(question_id=reference.id, rubric_snapshot={})
    assert _question_for_turn(session, turn) == reference


@pytest.mark.parametrize(
    ("score", "contradictions", "intent", "method"),
    [
        (0.95, [], "increase_difficulty", "decision"),
        (0.20, [], "verify_gap", "mechanism"),
        (
            0.65,
            ["The boundary explanation conflicts with the prior account."],
            "resolve_contradiction",
            "diagnosis",
        ),
    ],
)
def test_scripted_answers_produce_different_next_objectives(
    client, monkeypatch, score, contradictions, intent, method
):
    headers = auth_header(client)
    resume_id = confirmed_resume(client, headers)
    agents = ScriptedAgents(score, contradictions)
    monkeypatch.setattr("app.application.interviews.get_agent_adapter", lambda: agents)
    client.put(
        "/api/consent", headers=headers, json={"hosted_processing": True, "long_term_memory": False}
    )
    session_id = role_session(client, headers, resume_id)
    first = client.post(f"/api/sessions/{session_id}/start", headers=headers).json()
    answer = "I isolated the request validation boundary and checked the rejected input."
    prior_answer = "I checked ownership on the server before changing any record."
    if contradictions:
        agents.contradictions = []
        agents.score = 0.95
        prior = client.post(
            f"/api/sessions/{session_id}/answers",
            headers=headers,
            json={
                "answer": prior_answer,
                "idempotency_key": "adaptive-prior-evidence",
            },
        )
        assert prior.status_code == 200
        first = prior.json()
        agents.score, agents.contradictions = score, contradictions
        answer = "I trusted the client owner field and did not check ownership on the server."
    response = client.post(
        f"/api/sessions/{session_id}/answers",
        headers=headers,
        json={"answer": answer, "idempotency_key": "adaptive-answer-1"},
    )
    assert response.status_code == 200
    request = agents.requests[-1]
    assert request["intent"] == intent
    assert request["assessment_objective"]["evidence_objective"] == method
    assert request["previous_answer_excerpt"] == answer
    if contradictions:
        assert set(request["previous_evidence"]) == {prior_answer, answer}
    else:
        assert request["previous_evidence"] == [answer]
    with SessionLocal() as db:
        original = db.get(InterviewTurn, first["turn"]["id"])
        next_turn = db.get(InterviewTurn, response.json()["turn"]["id"])
        assert next_turn.parent_turn_id == original.id
        assert next_turn.question_signature != original.question_signature
        assert (next_turn.difficulty > original.difficulty) == (score >= 0.78)
    # A second vague response moves on rather than indefinitely re-verifying.
    if score < 0.45:
        client.post(
            f"/api/sessions/{session_id}/answers",
            headers=headers,
            json={"answer": answer, "idempotency_key": "adaptive-answer-2"},
        )
        assert agents.requests[-1]["intent"] == "switch_competency"
        with SessionLocal() as db:
            state_record = db.scalar(
                select(SessionCompetencyState).where(
                    SessionCompetencyState.session_id == session_id,
                    SessionCompetencyState.competency_id == original.primary_competency_id,
                )
            )
            assert state_record.independent_evidence_count == 1
            aggregates = list(
                db.scalars(
                    select(CompetencyEvidence).where(
                        CompetencyEvidence.session_id == session_id,
                        CompetencyEvidence.criterion_id == "aggregate",
                    )
                )
            )
            assert len(aggregates) == 2
            assert aggregates[0].novelty_family == aggregates[1].novelty_family


def test_migration_from_0006_preserves_existing_tables(tmp_path, monkeypatch):
    from alembic import command
    from alembic.config import Config
    from app.config import get_settings
    from app.infrastructure.crypto import encrypt_text
    from sqlalchemy import create_engine, inspect, text
    from sqlalchemy.orm import Session

    path = tmp_path / "migration.db"
    monkeypatch.setenv("INTERVIEWFORGE_DATABASE_URL", f"sqlite:///{path}")
    get_settings.cache_clear()
    config = Config("alembic.ini")
    command.upgrade(config, "0006_role_free_projects")
    engine = create_engine(f"sqlite:///{path}")
    with engine.begin() as connection:
        connection.execute(
            text(
                "INSERT INTO users (id,email,password_hash,created_at) "
                "VALUES (:id,:email,:hash,:at)"
            ),
            {
                "id": "preserved",
                "email": "migration@example.com",
                "hash": "fixture",
                "at": "2026-10-03",
            },
        )
        connection.execute(
            text(
                "INSERT INTO resumes (id,user_id,original_filename,mime_type,"
                "encrypted_redacted_text,created_at) VALUES "
                "('old-resume','preserved','fixture.pdf','application/pdf',:content,'2026-10-03')"
            ),
            {"content": encrypt_text("Confirmed Python resume.")},
        )
        connection.execute(
            text(
                "INSERT INTO resume_versions (id,resume_id,encrypted_redacted_text,"
                "source_hash,confirmed_at) "
                "VALUES ('old-version','old-resume',:content,:hash,'2026-10-03')"
            ),
            {"content": encrypt_text("Confirmed Python resume."), "hash": "f" * 64},
        )
        connection.execute(
            text(
                "INSERT INTO assessment_sessions (id,user_id,resume_version_id,role_id,"
                "role_version,policy,status,created_at) VALUES "
                "('old-session','preserved','old-version','backend-engineer','v2.0',"
                "'optimized_adaptive','paused','2026-10-03')"
            )
        )
        reference = get_questions("backend-engineer")[0]
        connection.execute(
            text(
                "INSERT INTO interview_turns (id,session_id,sequence,question_id,question_version,"
                "primary_competency_id,encrypted_question,status,asked_at) VALUES "
                "('old-turn','old-session',1,:question_id,'v2.0',:competency,:question,"
                "'asked','2026-10-03')"
            ),
            {
                "question_id": reference.id,
                "competency": reference.primary_competency_id,
                "question": encrypt_text(reference.template),
            },
        )
    command.upgrade(config, "head")
    with engine.connect() as connection:
        assert connection.execute(text("SELECT id FROM users")).scalar_one() == "preserved"
        assert (
            connection.execute(text("SELECT version_num FROM alembic_version")).scalar_one()
            == "0021_inference_slot_releases"
        )
    inspector = inspect(engine)
    assert {"revision_bookmarks", "revision_attempts"} <= set(inspector.get_table_names())
    assert "rubric_snapshot" in {
        column["name"] for column in inspector.get_columns("interview_turns")
    }
    with Session(engine) as db:
        historical = db.get(InterviewTurn, "old-turn")
        session_record = db.get(AssessmentSession, "old-session")
        assert historical.rubric_snapshot == {} and historical.assessment_objective == {}
        assert _question_for_turn(session_record, historical) == reference
        assert decrypt_text(historical.encrypted_question) == reference.template
    engine.dispose()
