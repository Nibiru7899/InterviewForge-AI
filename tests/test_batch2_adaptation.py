"""Exact context provenance and answer-driven selection, without hosted inference."""

from hashlib import sha256

import pytest
from app.agents.contracts import EvaluatorOutput
from app.application.candidate_context import anchor_payload, register_topics
from app.assessment.objectives import select_objective
from app.infrastructure.crypto import encrypt_text
from app.infrastructure.database import SessionLocal
from app.infrastructure.models import (
    AgentCall,
    AssessmentSession,
    CandidateTopicAnchor,
    InterviewTurn,
    SessionCompetencyState,
    User,
)
from app.roles.catalog import get_role
from conftest import auth_header
from sqlalchemy import func, select
from test_objectives_revision import state
from test_phase2_operations import OperationalAgents


def context_turn(db, answer, question="How do training and test examples differ?"):
    user = User(email="context@example.com", password_hash="synthetic")
    db.add(user)
    db.flush()
    session = AssessmentSession(
        user_id=user.id,
        role_id="ai-ml-engineer",
        role_version="v2.0",
        job_targeting={"required_topic_ids": ["ml.llm-systems.adaptation"]},
    )
    db.add(session)
    db.flush()
    turn = InterviewTurn(
        session_id=session.id,
        sequence=1,
        question_id="synthetic",
        question_version="v1",
        primary_competency_id="ml.fundamentals",
        encrypted_question=encrypt_text(question),
        encrypted_answer=encrypt_text(answer),
        status="answered",
    )
    db.add(turn)
    db.commit()
    return session, turn


@pytest.mark.parametrize(
    "answer,question,stance,eligible",
    [
        (
            "I used LoRA in training with frozen base weights and trainable adapter parameters.",
            "Explain generalization?",
            "introduced",
            True,
        ),
        (
            "I never used LoRA in training with frozen base weights "
            "or trainable adapter parameters.",
            "Explain generalization?",
            "denied",
            False,
        ),
        ("LoRA.", "How does LoRA work?", "repeated", False),
        (
            "LoRA uses frozen base weights and trainable adapter parameters during training.",
            "How does LoRA work?",
            "repeated",
            False,
        ),
        (
            "LoRA was not used in our training because no adapter parameters were implemented.",
            "Explain generalization?",
            "denied",
            False,
        ),
        (
            "LoRA Docker Kubernetes Terraform quantum blockchain synergy.",
            "Explain generalization?",
            "introduced",
            False,
        ),
    ],
)
def test_anchor_polarity_and_repetition(answer, question, stance, eligible):
    with SessionLocal() as db:
        session, turn = context_turn(db, answer, question)
        register_topics(db, session, turn, answer, None)
        db.commit()
        anchors = anchor_payload(db, session)
        anchor = next(a for a in anchors if a["topic_id"] == "ml.llm-systems.adaptation")
        assert anchor["stance"] == stance and anchor["probe_eligible"] is eligible
        assert anchor["source_valid"] and anchor["relevance"] == "job"
        assert answer[anchor["start_offset"] : anchor["end_offset"]] == anchor["quote"]
        assert anchor["answer_version"] == sha256(answer.encode()).hexdigest()
        assert db.scalar(select(func.count()).select_from(SessionCompetencyState)) == 0
        # Idempotent refresh/retry cannot duplicate anchors or infer scores.
        register_topics(db, session, turn, answer, None)
        db.commit()
        assert len(anchor_payload(db, session)) == len(anchors)


def test_proposals_cannot_hide_negation_or_forge_provenance():
    answer = "I never used LoRA in training because adapter parameters were not implemented."
    with SessionLocal() as db:
        session, turn = context_turn(db, answer)
        evaluation = EvaluatorOutput(
            criteria=[],
            reliability=1,
            topic_proposals=[
                {
                    "topic_id": "ml.llm-systems.adaptation",
                    "start_offset": 13,
                    "end_offset": 17,
                    "quote": "LoRA",
                },
                {
                    "topic_id": "backend.databases.indexes",
                    "start_offset": 0,
                    "end_offset": 3,
                    "quote": "SQL",
                },
                {
                    "topic_id": "ml.production.inference",
                    "start_offset": 9999,
                    "end_offset": 10000,
                    "quote": "latency",
                },
            ],
        )
        register_topics(db, session, turn, answer, evaluation)
        db.commit()
        anchors = anchor_payload(db, session)
        assert len(anchors) == 1 and anchors[0]["stance"] == "denied"
        assert not anchors[0]["probe_eligible"]


def test_malformed_optional_proposals_do_not_destroy_core_evaluation():
    evaluation = EvaluatorOutput.model_validate(
        {
            "criteria": [],
            "reliability": 0.9,
            "topic_proposals": ["bad", None, *[{"topic_id": "unknown"}] * 20],
        }
    )
    assert len(evaluation.topic_proposals) == 8 and evaluation.reliability == 0.9
    assert (
        EvaluatorOutput.model_validate(
            {"criteria": [], "reliability": 1, "topic_proposals": "bad"}
        ).topic_proposals
        == []
    )


def test_reviewed_job_depth_bounds_questions_without_changing_mastery():
    from app.application.job_targeting import map_job_description

    role = get_role("backend-engineer")
    mapping = map_job_description("Required: REST; Preferred: REST", role)
    assert mapping["target_depths"]["backend.api-design.contracts"] == "application"
    skill = state("backend.api-design", mastery=0.9, uncertainty=0.2, evidence_count=3)
    skill.independent_evidence_count = 3
    targets = {t.id: "mechanism" for t in role.competencies[1].subtopics}
    objective, _, _ = select_objective(
        role.id,
        [skill],
        [],
        None,
        None,
        "switch_competency",
        None,
        "optimized_adaptive",
        job_target_depths=targets,
    )
    assert objective.difficulty <= 0.4 and objective.payload()["job_target_depth"] == "mechanism"
    assert skill.mastery == 0.9


def test_history_is_encrypted_and_changed_source_cannot_be_reused():
    answer = "I used LoRA in training with frozen base weights and trainable adapter parameters."
    with SessionLocal() as db:
        session, turn = context_turn(db, answer)
        register_topics(db, session, turn, answer, None)
        db.commit()
        session_id, turn_id = session.id, turn.id
        row = db.scalar(select(CandidateTopicAnchor))
        assert "LoRA" not in row.encrypted_quote
        # Python negative slices can reproduce a quote but are invalid provenance.
        row.start_offset = -len(answer)
        db.commit()
        assert not anchor_payload(db, session)[0]["source_valid"]
        row.start_offset = 0
        db.commit()
    with SessionLocal() as db:
        session = db.get(AssessmentSession, session_id)
        assert anchor_payload(db, session)[0]["source_valid"]
        db.get(InterviewTurn, turn_id).encrypted_answer = encrypt_text("Different answer version")
        db.commit()
        assert not anchor_payload(db, session)[0]["probe_eligible"]


def test_model_excerpt_cannot_turn_long_negated_context_into_positive_familiarity():
    quote = "LoRA in training with frozen base weights and trainable adapter parameters"
    answer = "I never used " + quote + " because " + "unrelated context " * 100
    with SessionLocal() as db:
        session, turn = context_turn(db, answer)
        start = answer.index("LoRA")
        evaluation = EvaluatorOutput(
            criteria=[],
            reliability=1,
            topic_proposals=[
                {
                    "topic_id": "ml.llm-systems.adaptation",
                    "start_offset": start,
                    "end_offset": start + len(quote),
                    "quote": quote,
                }
            ],
        )
        register_topics(db, session, turn, answer, evaluation)
        db.commit()
        assert not any(a["probe_eligible"] for a in anchor_payload(db, session))


@pytest.mark.parametrize("policy", ["incumbent", "none", "50/50", "70/30", "80/20"])
def test_preference_inactive_without_context_and_never_overrides_breadth(policy):
    states = [state("backend.api-design"), state("backend.python")]
    obj, audit, _ = select_objective(
        "backend-engineer",
        states,
        [],
        None,
        None,
        "switch_competency",
        None,
        "optimized_adaptive",
        context_policy=policy,
        remaining_questions=2,
    )
    assert obj and audit["familiarity_active"] == 0
    states[0].familiarity = {
        t.id: {"mentioned_in_resume": True}
        for t in get_role("backend-engineer").competencies[1].subtopics
    }
    history = [
        InterviewTurn(
            session_id="s",
            sequence=i,
            primary_competency_id="backend.api-design",
            assessment_objective={"subtopic_id": "backend.api-design.contracts"},
        )
        for i in (1, 2, 3)
    ]
    obj, audit, _ = select_objective(
        "backend-engineer",
        states,
        history,
        None,
        "backend.api-design",
        "deepen",
        0.8,
        "optimized_adaptive",
        context_policy=policy,
        remaining_questions=1,
    )
    assert obj.competency_id == "backend.python" and audit["breadth_guard"] == 1


def test_bounded_focus_stays_in_its_verified_gap_and_budget_is_hard():
    states = [state("backend.api-design"), state("backend.python")]
    history = [
        InterviewTurn(
            session_id="s",
            sequence=i,
            primary_competency_id="backend.api-design",
            assessment_objective={"subtopic_id": "backend.api-design.contracts"},
        )
        for i in (1, 2, 3)
    ]
    obj, _, _ = select_objective(
        "backend-engineer",
        states,
        history,
        None,
        "backend.api-design",
        "deepen",
        0.8,
        "optimized_adaptive",
        remaining_questions=2,
        focused_competency_id="backend.api-design",
    )
    assert (
        obj.competency_id == "backend.api-design" and obj.topic.id != "backend.api-design.contracts"
    )
    assert (
        select_objective(
            "backend-engineer",
            states,
            history,
            None,
            None,
            "switch_competency",
            None,
            "optimized_adaptive",
            remaining_questions=0,
        )[0]
        is None
    )


@pytest.mark.parametrize(
    "answer,introduces",
    [
        (
            "I used LoRA in training with frozen base weights and trainable adapter parameters.",
            True,
        ),
        (
            "I would compare held-out examples and training examples "
            "because this tests generalization.",
            False,
        ),
        (
            "I never used LoRA in training with frozen base weights "
            "or trainable adapter parameters.",
            False,
        ),
    ],
)
def test_actual_answer_changes_next_objective_and_calls_are_not_multiplied(
    client, monkeypatch, answer, introduces
):
    headers = auth_header(client)
    fake = OperationalAgents()
    fake.score = 0.6
    monkeypatch.setattr("app.application.interviews.get_agent_adapter", lambda: fake)
    monkeypatch.setattr("app.application.reports.get_agent_adapter", lambda: fake)
    client.put("/api/consent", headers=headers, json={"hosted_processing": True})
    session_id = client.post(
        "/api/sessions", headers=headers, json={"role_id": "ai-ml-engineer"}
    ).json()["id"]
    first = client.post(f"/api/sessions/{session_id}/start", headers=headers)
    assert first.status_code == 200, first.text
    response = client.post(
        f"/api/sessions/{session_id}/answers",
        headers=headers,
        json={"answer": answer, "idempotency_key": "context-answer-1"},
    )
    assert response.status_code == 200, response.text
    repeated = client.post(
        f"/api/sessions/{session_id}/answers",
        headers=headers,
        json={"answer": answer, "idempotency_key": "context-answer-1"},
    )
    assert repeated.json()["turn"] == response.json()["turn"]
    with SessionLocal() as db:
        turns = db.scalars(
            select(InterviewTurn)
            .where(InterviewTurn.session_id == session_id)
            .order_by(InterviewTurn.sequence)
        ).all()
        assert (
            turns[-1].assessment_objective["subtopic_id"] == "ml.llm-systems.adaptation"
        ) is introduces
        assert (
            db.scalar(
                select(func.count())
                .select_from(AgentCall)
                .where(AgentCall.session_id == session_id, AgentCall.agent_role == "evaluator")
            )
            == 1
        )
        assert all(
            s.mastery == 0.5
            for s in db.scalars(
                select(SessionCompetencyState).where(
                    SessionCompetencyState.session_id == session_id,
                    SessionCompetencyState.competency_id == "ml.llm-systems",
                )
            )
        )
    export = client.get("/api/privacy/export", headers=headers).json()
    assert "candidate_topic_anchors" in export
    other = auth_header(client, "other-context@example.com")
    assert client.get(f"/api/sessions/{session_id}/report", headers=other).status_code == 404
