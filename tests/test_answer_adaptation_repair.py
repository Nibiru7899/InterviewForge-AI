"""Answer-conditioned integration tests, scripted evaluations, no semantic-quality claim."""

import json

import pytest
from app.agents.contracts import EvaluatorOutput, InterviewerOutput
from app.agents.deepseek import AgentRole, InvocationResult
from app.application.interviews import _generation_message
from app.assessment.objectives import repeats, select_objective
from app.config import get_settings
from app.infrastructure.database import SessionLocal
from app.infrastructure.models import AgentCall, AssessmentSession, InterviewTurn, PlannerAction
from sqlalchemy import select

from tests.conftest import auth_header
from tests.test_objectives_revision import ScriptedAgents, confirmed_resume, state


class AnswerAgents(ScriptedAgents):
    def __init__(self, case):
        super().__init__(score=0.9)
        self.case = case
        self.fail_questions = False

    def invoke(self, role, system_prompt, user_prompt, output_schema, strict_schema=False):
        result = super().invoke(role, system_prompt, user_prompt, output_schema, strict_schema)
        if role == AgentRole.INTERVIEWER:
            request = json.loads(user_prompt)
            if self.fail_questions:
                return InvocationResult(None, "fake-free", "fallback", "timeout", 1)
            return InvocationResult(
                InterviewerOutput(
                    question=request["wording_requirements"]["approved_reference_question"]
                ),
                "fake-free",
                "success",
                None,
                1,
            )
        if role == AgentRole.EVALUATOR and isinstance(result.payload, EvaluatorOutput):
            if self.case == "unavailable":
                for criterion in result.payload.criteria:
                    criterion.quote = "fabricated quote absent from the answer"
                return result
            scores = {
                "correct": (0.9, 0.9, 0.9),
                "wrong": (0.1, 0.7, 0.7),
                "partial": (0.9, 0.9, 0.1),
                "vague": (0.2, 0.2, 0.2),
            }.get(self.case, (0.9, 0.9, 0.9))
            for criterion, score in zip(result.payload.criteria, scores, strict=True):
                criterion.score = score
            result.payload.answer_completeness = 0.2 if self.case == "vague" else 0.9
        return result


def begin(client, monkeypatch, case, role="backend-engineer"):
    monkeypatch.setenv("INTERVIEWFORGE_CRITERION_TARGETED_FOLLOWUPS", "true")
    get_settings.cache_clear()
    agents = AnswerAgents(case)
    monkeypatch.setattr("app.application.interviews.get_agent_adapter", lambda: agents)
    headers = auth_header(client)
    resume = confirmed_resume(client, headers)
    created = client.post(
        "/api/sessions", headers=headers, json={"role_id": role, "resume_id": resume}
    )
    assert created.status_code == 201
    sid = created.json()["id"]
    client.put("/api/consent", headers=headers, json={"hosted_processing": True})
    first = client.post(f"/api/sessions/{sid}/start", headers=headers)
    assert first.status_code == 200
    return agents, headers, sid, first.json()


@pytest.mark.parametrize(
    "case,answer,action,method",
    [
        (
            "correct",
            "I validate the API contract before committing the database transaction.",
            "increase_difficulty",
            "decision",
        ),
        (
            "wrong",
            "I trust every user supplied owner identifier without an authorization check.",
            "verify_gap",
            "mechanism",
        ),
        (
            "partial",
            "I check ownership in the API but have not verified the failure cases.",
            "verify_gap",
            "validation",
        ),
        ("vague", "I used the usual API approach and it seemed fine.", "verify_gap", "mechanism"),
        (
            "unavailable",
            "I cannot give a concrete example of my API implementation yet.",
            "verify_gap",
            None,
        ),
    ],
)
def test_answers_drive_guarded_next_question(client, monkeypatch, case, answer, action, method):
    agents, headers, sid, first = begin(client, monkeypatch, case)
    response = client.post(
        f"/api/sessions/{sid}/answers",
        headers=headers,
        json={"answer": answer, "idempotency_key": "answer-" + case},
    )
    assert response.status_code == 200, response.text
    live = response.json()
    assert live["turn"] and live["turn"]["question"] != first["turn"]["question"]
    with SessionLocal() as db:
        prior = db.get(InterviewTurn, first["turn"]["id"])
        next_turn = db.get(InterviewTurn, live["turn"]["id"])
        decision = db.scalar(select(PlannerAction).where(PlannerAction.after_turn_id == prior.id))
        assert decision.approved_action == action
        assert next_turn.parent_turn_id == prior.id
        if method:
            assert next_turn.assessment_objective["evidence_objective"] == method
        if case == "partial":
            assert (
                next_turn.assessment_objective["criterion_target"]["criterion_id"] == "verification"
            )
        if case == "unavailable":
            assert prior.status == "evaluated_without_evidence"
            assert "criterion_target" not in prior.follow_up_signals
            assert "Evaluator evidence failed validation" in live["generation_message"]
            calls = list(
                db.scalars(
                    select(AgentCall).where(
                        AgentCall.session_id == sid, AgentCall.agent_role == "evaluator"
                    )
                )
            )
            assert all(call.failure_code == "evidence_validation_rejected" for call in calls)
    request = agents.requests[-1]
    context = request["follow_up_signals"]["answer_context"]
    assert request["previous_answer_excerpt"] == answer
    assert context["source_turn_id"] == first["turn"]["id"]
    assert context["previous_question"] == first["turn"]["question"]
    assert context["evaluation_state"] == ("unavailable" if case == "unavailable" else "accepted")
    if case != "unavailable":
        assert context["accepted_criterion_evidence"]
        assert "score" not in json.dumps(context)
    duplicate = client.post(
        f"/api/sessions/{sid}/answers",
        headers=headers,
        json={"answer": answer, "idempotency_key": "answer-" + case},
    )
    assert duplicate.json()["turn"]["id"] == live["turn"]["id"]


def test_failed_provider_still_uses_answer_target_and_retains_provenance(client, monkeypatch):
    agents, headers, sid, first = begin(client, monkeypatch, "partial")
    agents.fail_questions = True
    response = client.post(
        f"/api/sessions/{sid}/answers",
        headers=headers,
        json={
            "answer": "I check ownership but have not tested invalid owner IDs.",
            "idempotency_key": "offline-case",
        },
    )
    live = response.json()
    assert live["generation_state"] == "standard_fallback"
    assert "You said" in live["turn"]["question"]
    assert "controlled test" in live["turn"]["question"]
    with SessionLocal() as db:
        turn = db.get(InterviewTurn, live["turn"]["id"])
        assert turn.fallback_reason == "timeout"
        assert turn.generation_validation["original_generation"]["reasons"] == ["timeout"]
        assert turn.assessment_objective["criterion_target"]["criterion_id"] == "verification"


def test_same_probe_cannot_be_reasked_using_a_different_scenario():
    from app.roles.catalog import get_role

    competency = get_role("backend-engineer").competencies[0]
    topic = competency.subtopics[0]
    prior = InterviewTurn(
        session_id="s",
        sequence=1,
        primary_competency_id=competency.id,
        question_intent="switch_competency",
        assessment_objective={"subtopic_id": topic.id, "evidence_objective": "mechanism"},
    )
    selected, _, excluded = select_objective(
        "backend-engineer",
        [state(competency.id)],
        [prior],
        None,
        competency.id,
        "increase_difficulty",
        0.5,
        "optimized_adaptive",
        remaining_questions=6,
    )
    assert (selected.topic.id, selected.method) != (topic.id, "mechanism")
    assert excluded[f"{topic.id}:mechanism"] == "evidence_probe_already_asked"


def test_quality_warning_does_not_mislabel_validation_as_provider_failure():
    message = _generation_message("does_not_test_selected_subtopic", True)
    assert "failed validation" in message and "unavailable" not in message


def test_contradiction_priority_and_followup_limits(client, monkeypatch):
    agents, headers, sid, first = begin(client, monkeypatch, "correct")
    answer = "I check the authenticated owner before returning the document."
    client.post(
        f"/api/sessions/{sid}/answers",
        headers=headers,
        json={"answer": answer, "idempotency_key": "first-answer"},
    )
    agents.contradictions = ["validated conflict"]
    agents.case = "partial"
    response = client.post(
        f"/api/sessions/{sid}/answers",
        headers=headers,
        json={
            "answer": "I return the document without checking the owner.",
            "idempotency_key": "conflict",
        },
    )
    assert response.status_code == 200
    with SessionLocal() as db:
        actions = list(
            db.scalars(
                select(PlannerAction)
                .where(PlannerAction.session_id == sid)
                .order_by(PlannerAction.created_at)
            )
        )
        assert actions[-1].approved_action == "resolve_contradiction"
        turn = db.get(InterviewTurn, response.json()["turn"]["id"])
        assert turn.question_intent == "resolve_contradiction"
        assert "criterion_target" not in turn.assessment_objective
        session = db.get(AssessmentSession, sid)
        assert turn.sequence <= session.question_budget


def test_semantic_paraphrase_guard_is_source_independent():
    assert repeats(
        (
            "How would you test and verify baseline comparisons "
            "in a realistic implementation during normal operation?"
        ),
        (
            "How would you test and verify baseline comparisons "
            "in a realistic implementation under normal operation?"
        ),
    )


@pytest.mark.parametrize("role", ["ai-ml-engineer", "devops-sre-engineer"])
@pytest.mark.parametrize("case,method", [("wrong", "mechanism"), ("partial", "validation")])
def test_targeting_is_not_limited_to_backend_role(client, monkeypatch, role, case, method):
    agents, headers, sid, first = begin(client, monkeypatch, case, role)
    response = client.post(
        f"/api/sessions/{sid}/answers",
        headers=headers,
        json={
            "answer": "I used a simple comparison but have not checked the failure cases.",
            "idempotency_key": "other-role-answer",
        },
    )
    assert response.status_code == 200
    with SessionLocal() as db:
        turn = db.get(InterviewTurn, response.json()["turn"]["id"])
        assert turn.assessment_objective["evidence_objective"] == method
        assert turn.assessment_objective["criterion_target"]
        assert turn.parent_turn_id == first["turn"]["id"]
    assert (
        agents.requests[-1]["follow_up_signals"]["answer_context"]["evaluation_state"] == "accepted"
    )


def test_unavailable_evaluation_cannot_consume_unbounded_clarifications(client, monkeypatch):
    _, headers, sid, _ = begin(client, monkeypatch, "unavailable")
    with SessionLocal() as db:
        db.get(AssessmentSession, sid).question_budget = 3
        db.commit()
    for index in range(3):
        response = client.post(
            f"/api/sessions/{sid}/answers",
            headers=headers,
            json={
                "answer": "I cannot provide a concrete example yet.",
                "idempotency_key": f"unavailable-answer-{index}",
            },
        )
        assert response.status_code == 200
    assert response.json()["status"] == "completed"
    with SessionLocal() as db:
        turns = list(db.scalars(select(InterviewTurn).where(InterviewTurn.session_id == sid)))
        assert len(turns) == 3
        assert sum(t.question_intent == "verify_gap" for t in turns) <= 1
        assert all("criterion_target" not in t.assessment_objective for t in turns)


def test_disabled_flag_does_not_target_a_criterion(client, monkeypatch):
    _, headers, sid, _ = begin(client, monkeypatch, "partial")
    monkeypatch.setenv("INTERVIEWFORGE_CRITERION_TARGETED_FOLLOWUPS", "false")
    get_settings.cache_clear()
    response = client.post(
        f"/api/sessions/{sid}/answers",
        headers=headers,
        json={
            "answer": "I checked ownership but not the invalid-input cases.",
            "idempotency_key": "disabled-followup",
        },
    )
    assert response.status_code == 200
    with SessionLocal() as db:
        turn = db.get(InterviewTurn, response.json()["turn"]["id"])
        assert "criterion_target" not in turn.assessment_objective
