from dataclasses import replace

import pytest
from app.agents.deepseek import AgentRole, InvocationResult
from app.application.reports import _merge_memory
from app.infrastructure.database import SessionLocal
from app.infrastructure.models import (
    AssessmentReport,
    AssessmentSession,
    InterviewTurn,
    SkillMemory,
)
from sqlalchemy import select

from tests.test_phase2_operations import setup


def historical_memory(sid, competency_id):
    with SessionLocal() as db:
        session = db.get(AssessmentSession, sid)
        memory = SkillMemory(
            user_id=session.user_id,
            role_id=session.role_id,
            competency_id=competency_id,
            status="strong_evidence",
            mastery_summary=0.90,
            evidence_sessions=3,
        )
        db.add(memory)
        db.commit()
        return memory.id


def memory_snapshot(memory_id):
    with SessionLocal() as db:
        memory = db.get(SkillMemory, memory_id)
        return memory.mastery_summary, memory.status, memory.evidence_sessions, memory.updated_at


@pytest.mark.parametrize("failure", ["timeout", "invalid", "consent_disabled", "unanswered"])
def test_failed_completion_preserves_supported_progress_and_report(client, monkeypatch, failure):
    headers, sid, fake, _, _ = setup(client, monkeypatch)
    url = f"/api/sessions/{sid}"
    assert client.post(url + "/start", headers=headers).status_code == 200
    with SessionLocal() as db:
        turn = db.scalar(select(InterviewTurn).where(InterviewTurn.session_id == sid))
        competency = turn.primary_competency_id
    memory_id = historical_memory(sid, competency)
    before = memory_snapshot(memory_id)
    original_invoke = fake.invoke

    def invoke(role, *args):
        result = original_invoke(role, *args)
        if role is AgentRole.EVALUATOR:
            if failure == "timeout":
                return InvocationResult(None, "offline-fake:free", "fallback", "timeout", 0)
            if failure == "invalid":
                return replace(result, payload=result.payload.model_copy(update={"criteria": []}))
        return result

    monkeypatch.setattr(fake, "invoke", invoke)
    client.put(
        "/api/consent",
        headers=headers,
        json={"hosted_processing": failure != "consent_disabled", "long_term_memory": True},
    )
    if failure != "unanswered":
        response = client.post(
            url + "/answers",
            headers=headers,
            json={
                "answer": "I validated resource ownership before persisting the request.",
                "idempotency_key": "phase-one-failed-answer",
            },
        )
        assert response.status_code == 200
    assert client.post(url + "/finish", headers=headers).status_code == 200
    report = client.get(url + "/report", headers=headers).json()
    area = next(item for item in report["competencies"] if item["competency_id"] == competency)
    assert area["status"] == (
        "not_assessed" if failure == "unanswered" else "answered_evaluation_unavailable"
    )
    assert area["mastery"] == 0.5
    assert memory_snapshot(memory_id) == before
    with SessionLocal() as db:
        saved = db.scalar(select(AssessmentReport).where(AssessmentReport.session_id == sid))
        ciphertext = saved.encrypted_facts, saved.encrypted_narrative
    for _ in range(3):
        assert client.get(url + "/report", headers=headers).json() == report
    assert memory_snapshot(memory_id) == before
    with SessionLocal() as db:
        saved = db.scalar(select(AssessmentReport).where(AssessmentReport.session_id == sid))
        assert (saved.encrypted_facts, saved.encrypted_narrative) == ciphertext


@pytest.mark.parametrize(
    "status",
    [
        "not_assessed",
        "insufficient_evidence",
        "answered_evaluation_unavailable",
        "below_target_estimate",
        "unresolved_contradiction",
        "unknown_future_status",
        "strong_evidence",
        "meets_target",
        "improvement_needed",
    ],
)
def test_non_evaluable_results_cannot_create_or_overwrite_memory(client, monkeypatch, status):
    headers, sid, _, _, _ = setup(client, monkeypatch)
    memory_id = historical_memory(sid, "backend.python")
    before = memory_snapshot(memory_id)
    with SessionLocal() as db:
        session = db.get(AssessmentSession, sid)
        from app.infrastructure.models import User

        user = db.get(User, session.user_id)
        _merge_memory(
            db,
            user,
            session,
            {
                "competencies": [
                    {"competency_id": key, "status": status, "mastery": 0.5}
                    for key in ["backend.python", "backend.databases"]
                ]
            },
        )
        db.commit()
        assert (
            db.scalar(
                select(SkillMemory.id).where(SkillMemory.competency_id == "backend.databases")
            )
            is None
        )
    assert memory_snapshot(memory_id) == before


def test_supported_new_evidence_updates_memory_exactly_once(client, monkeypatch):
    headers, sid, fake, _, _ = setup(client, monkeypatch)
    fake.score = 0.2
    url = f"/api/sessions/{sid}"
    client.put(
        "/api/consent",
        headers=headers,
        json={
            "hosted_processing": True,
            "long_term_memory": True,
        },
    )
    assert client.post(url + "/start", headers=headers).status_code == 200
    with SessionLocal() as db:
        turn = db.scalar(select(InterviewTurn).where(InterviewTurn.session_id == sid))
        competency = turn.primary_competency_id
    memory_id = historical_memory(sid, competency)
    for index, answer in enumerate(
        [
            "I accepted every unknown field and never checked which account owned the record.",
            "The deployed client crashed on the extra response property; "
            "no compatibility test existed.",
        ]
    ):
        assert (
            client.post(
                url + "/answers",
                headers=headers,
                json={
                    "answer": answer,
                    "idempotency_key": f"phase-one-valid-answer-{index}",
                },
            ).status_code
            == 200
        )
    client.post(url + "/finish", headers=headers)
    report = client.get(url + "/report", headers=headers).json()
    area = next(item for item in report["competencies"] if item["competency_id"] == competency)
    assert area["status"] == "improvement_needed"
    assert area["independent_evidence_count"] >= 2
    after = memory_snapshot(memory_id)
    assert after[0] == pytest.approx(0.25 * 0.90 + 0.75 * area["mastery"])
    assert after[1:3] == ("improvement_needed", 4)
    for _ in range(3):
        assert client.get(url + "/report", headers=headers).json() == report
    assert memory_snapshot(memory_id) == after
