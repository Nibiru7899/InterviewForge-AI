"""Regression tests for fail-proof question generation and evaluation."""

from app.agents.deepseek import AgentRole, InvocationResult
from app.application.interviews import _locate_quote, _normalize_evaluation
from app.assessment.questions import get_questions
from app.evals.stage8a import evaluation
from test_objectives_revision import (
    ScriptedAgents,
    auth_header,
    confirmed_resume,
    role_session,
)


def test_quote_reanchors_across_whitespace_case_and_typography():
    answer = "I check the\nprocess state first.  D means blocked on I/O — not CPU."
    start, end = _locate_quote(answer, "check the process STATE first. d means blocked")
    assert answer[start:end] == "check the\nprocess state first.  D means blocked"
    start, end = _locate_quote(answer, "blocked on I/O - not CPU.")
    assert answer[start:end] == "blocked on I/O — not CPU."


def test_quote_reanchoring_never_accepts_paraphrase_or_ambiguity():
    answer = "I use locks. Then I use locks again."
    assert _locate_quote(answer, "I use mutexes") is None
    assert _locate_quote(answer, "i use locks") is None  # occurs twice: ambiguous
    assert _locate_quote(answer, "x") is None


def test_evaluation_with_normalised_quote_is_accepted_with_the_exact_answer_text():
    question = get_questions("backend-engineer")[0]
    answer = "I validate input first,\nthen run the transaction and measure the boundary."
    raw = evaluation(question, answer, [0.8] * len(question.rubric))
    for item in raw.criteria:
        item.quote = "validate input first, then run the transaction"
        item.start_offset, item.end_offset = 3, 9  # wrong offsets
    normalized = _normalize_evaluation(raw, question, answer)
    assert normalized is not None
    for item in normalized.criteria:
        assert answer[item.start_offset : item.end_offset] == item.quote
        assert item.quote == "validate input first,\nthen run the transaction"


def test_evaluation_with_invented_quote_is_still_rejected():
    question = get_questions("backend-engineer")[0]
    answer = "I validate input first and run the transaction."
    raw = evaluation(question, answer, [0.8] * len(question.rubric))
    raw.criteria[0].quote = "I rolled the database back automatically"
    assert _normalize_evaluation(raw, question, answer) is None


def test_question_missing_only_relevance_keywords_is_kept_not_replaced(client, monkeypatch):
    headers = auth_header(client)
    resume_id = confirmed_resume(client, headers)
    agents = ScriptedAgents()
    monkeypatch.setattr("app.application.interviews.get_agent_adapter", lambda: agents)
    monkeypatch.setattr(
        "app.application.interviews.validate_objective",
        lambda *args: ["does_not_test_selected_subtopic"],
    )
    client.put(
        "/api/consent", headers=headers, json={"hosted_processing": True, "long_term_memory": False}
    )
    session_id = role_session(client, headers, resume_id)
    live = client.post(f"/api/sessions/{session_id}/start", headers=headers).json()
    assert live["status"] != "completed" and live["turn"] is not None
    assert live["generation_state"] == "dynamic"
    assert len(agents.requests) == 2  # one corrective retry, then the safe question is kept


def test_malformed_evaluator_output_gets_one_retry_and_then_scores(client, monkeypatch):
    class FlakyEvaluator(ScriptedAgents):
        def __init__(self):
            super().__init__(0.9)
            self.evaluations = 0

        def invoke(self, role, *args):
            if role == AgentRole.EVALUATOR:
                self.evaluations += 1
                if self.evaluations == 1:
                    return InvocationResult(None, "fake", "fallback", "invalid_output", 1, 1)
            return super().invoke(role, *args)

    headers = auth_header(client)
    resume_id = confirmed_resume(client, headers)
    agents = FlakyEvaluator()
    monkeypatch.setattr("app.application.interviews.get_agent_adapter", lambda: agents)
    client.put(
        "/api/consent", headers=headers, json={"hosted_processing": True, "long_term_memory": False}
    )
    session_id = role_session(client, headers, resume_id)
    client.post(f"/api/sessions/{session_id}/start", headers=headers)
    answer = "I validated the API contracts before invoking the transaction boundary."
    response = client.post(
        f"/api/sessions/{session_id}/answers",
        headers=headers,
        json={"answer": answer, "idempotency_key": "failproof-answer-1"},
    )
    assert response.status_code == 200
    assert agents.evaluations == 2
    assert response.json()["generation_state"] == "dynamic"


def test_session_delete_removes_everything_and_is_owner_only(client, monkeypatch):
    from app.infrastructure.database import SessionLocal
    from app.infrastructure.models import AgentCall, AssessmentSession, InterviewTurn
    from sqlalchemy import func, select

    headers = auth_header(client)
    resume_id = confirmed_resume(client, headers)
    agents = ScriptedAgents(0.9)
    monkeypatch.setattr("app.application.interviews.get_agent_adapter", lambda: agents)
    client.put(
        "/api/consent", headers=headers, json={"hosted_processing": True, "long_term_memory": False}
    )
    session_id = role_session(client, headers, resume_id)
    client.post(f"/api/sessions/{session_id}/start", headers=headers)
    client.post(
        f"/api/sessions/{session_id}/answers",
        headers=headers,
        json={"answer": "I validate input before the transaction.", "idempotency_key": "del-1"},
    )
    other = auth_header(client, "intruder@example.com")
    assert client.delete(f"/api/sessions/{session_id}", headers=other).status_code == 404
    assert client.get(f"/api/sessions/{session_id}", headers=headers).status_code == 200
    assert client.delete(f"/api/sessions/{session_id}", headers=headers).status_code == 204
    assert client.get(f"/api/sessions/{session_id}", headers=headers).status_code == 404
    assert client.delete(f"/api/sessions/{session_id}", headers=headers).status_code == 404
    with SessionLocal() as db:
        for model in (InterviewTurn, AgentCall):
            count = db.scalar(
                select(func.count()).select_from(model).where(model.session_id == session_id)
            )
            assert count == 0
        assert db.get(AssessmentSession, session_id) is None
    assert client.get("/api/resumes", headers=headers).status_code == 200
    assert resume_id in [item["id"] for item in client.get("/api/resumes", headers=headers).json()]
