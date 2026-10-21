"""Synthetic acceptance evidence, not an evaluation of human learning gains."""

import json
from dataclasses import replace

import pytest
from app.infrastructure.crypto import encrypt_bound, encrypt_text
from app.infrastructure.database import SessionLocal
from app.infrastructure.models import (
    AgentCall,
    AssessmentReport,
    AssessmentSession,
    CompetencyEvidence,
    InterviewTurn,
    LearningPlan,
    LearningPlanAction,
)
from app.learning.catalog import EDGES, RESOURCES, Edge, nodes, topological, validate
from app.learning.evidence import project
from app.learning.planner import plan
from app.learning.schemas import Knowledge
from app.roles.catalog import get_role
from conftest import auth_header
from sqlalchemy import func, select


def knowledge(topic, state="demonstrated"):
    return Knowledge(
        topic_id=topic, state=state, source_status="synthetic", evidence_ids=["synthetic-evidence"]
    )


def request(**changes):
    return {
        "role_id": "ai-ml-engineer",
        "weekly_minutes": 180,
        "idempotency_key": "first",
        **changes,
    }


def test_catalog_graph_and_complete_pilot():
    validate()
    covered = {t for r in RESOURCES for t in r.topic_ids}
    ml = {t for t in nodes() if t.startswith("ml.")}
    assert len(ml) == 24 and ml <= covered
    order = topological(set(nodes()), EDGES)
    assert all(order.index(e.prerequisite) < order.index(e.dependent) for e in EDGES)
    assert all(
        r.access == "free" and r.verified_at and r.review_status == "reviewed" for r in RESOURCES
    )


@pytest.mark.parametrize(
    "edges",
    [
        (Edge("missing", "ml.python.arrays"),),
        (
            Edge("ml.python.arrays", "ml.python.pipelines"),
            Edge("ml.python.pipelines", "ml.python.arrays"),
        ),
        (Edge("ml.python.arrays", "ml.python.pipelines", "invalid"),),
    ],
)
def test_graph_rejects_invalid(edges):
    with pytest.raises(ValueError):
        validate(edges=edges)


@pytest.mark.parametrize("minutes", [15, 44, 74, 180, 2400])
def test_no_assessment_diagnostic_only_feasible_deterministic(minutes):
    result = plan("ai-ml-engineer", [], minutes)
    assert all(a.kind == "diagnostic" for a in result.actions)
    assert result.estimated_minutes == sum(a.minutes for a in result.actions) <= minutes
    assert result == plan("ai-ml-engineer", [], minutes)
    assert len({a.id for a in result.actions}) == len(result.actions)


def test_demonstrated_python_skips_beginner_and_lora_mention_unknown():
    ks = [knowledge("ml.python.arrays")]
    result = plan("ai-ml-engineer", ks, 2400)
    python = [a for a in result.actions if a.topic_id == "ml.python.arrays"]
    assert {a.kind for a in python} == {"advanced", "planned_reassessment"}
    assert [a.kind for a in result.actions if a.topic_id == "ml.llm-systems.adaptation"] == [
        "diagnostic"
    ]


def test_weakness_complete_bundle_and_unknown_prerequisite_preview():
    ks = [knowledge("ml.preprocessing.leakage", "supported_weakness")]
    blocked = plan("ai-ml-engineer", ks, 2400)
    assert not any(a.topic_id == "ml.preprocessing.leakage" for a in blocked.actions)
    assert any(
        u.topic_id == "ml.preprocessing.leakage" and u.prerequisite_path for u in blocked.unmet
    )
    ks.append(knowledge("ml.python.arrays"))
    result = plan("ai-ml-engineer", ks, 2400)
    actions = [a for a in result.actions if a.topic_id == "ml.preprocessing.leakage"]
    assert [a.kind for a in actions] == ["remediation", "exercise", "planned_reassessment"]
    assert actions[1].depends_on == [actions[0].id]
    assert "supported" in actions[0].reason.lower()


def test_soft_prerequisite_does_not_block_hard_does():
    ks = [knowledge("ml.llm-systems.adaptation", "supported_weakness")]
    edge = Edge("ml.deep-learning.attention", "ml.llm-systems.adaptation", "soft")
    soft = plan("ai-ml-engineer", ks, 2400, edges=(edge,))
    assert any(
        a.kind == "remediation" and a.topic_id == "ml.llm-systems.adaptation" for a in soft.actions
    )
    hard = plan("ai-ml-engineer", ks, 2400, edges=(replace(edge, kind="hard"),))
    assert not any(a.topic_id == "ml.llm-systems.adaptation" for a in hard.actions)


def test_bundle_does_not_fit_missing_resources_and_practice_not_mastery():
    ks = [knowledge("ml.python.arrays", "supported_weakness")]
    result = plan("ai-ml-engineer", ks, 74)
    assert not any(a.topic_id == "ml.python.arrays" for a in result.actions)
    unavailable = tuple(replace(r, available=False) for r in RESOURCES)
    result = plan("ai-ml-engineer", ks, 180, resources=unavailable)
    assert any("resource" in u.reason.lower() for u in result.unmet)
    result = plan("ai-ml-engineer", ks, 2400, practiced_topics={"ml.python.arrays"})
    assert result.knowledge[0].state == "supported_weakness"
    assert not any(
        a.kind == "exercise" and a.topic_id == "ml.python.arrays" for a in result.actions
    )
    assert any(
        a.kind == "planned_reassessment" and a.topic_id == "ml.python.arrays"
        for a in result.actions
    )


def test_prerequisite_closures_deduplicate_and_order():
    ks = [knowledge(t, "supported_weakness") for t in nodes() if t.startswith("ml.")]
    result = plan("ai-ml-engineer", ks, 2400)
    seen = set()
    for a in result.actions:
        assert set(a.depends_on) <= seen
        assert a.id not in seen
        seen.add(a.id)
    for topic in {a.topic_id for a in result.actions}:
        assert (
            sum(
                a.kind in {"remediation", "foundation"}
                for a in result.actions
                if a.topic_id == topic
            )
            <= 1
        )


def seed_report(user_id, status="improvement_needed", topic="ml.preprocessing.leakage"):
    with SessionLocal() as db:
        session = AssessmentSession(user_id=user_id, role_id="ai-ml-engineer", status="completed")
        db.add(session)
        db.flush()
        db.add(
            AssessmentReport(
                session_id=session.id,
                facts={"competencies": [{"competency_id": "ml.preprocessing", "status": status}]},
                encrypted_narrative=encrypt_text("Synthetic finalized report"),
                narrative_source="fixture",
            )
        )
        for i in range(2):
            turn = InterviewTurn(
                session_id=session.id,
                sequence=i,
                question_id=f"synthetic-{i}",
                question_version="v1",
                primary_competency_id="ml.preprocessing",
                assessment_objective={"subtopic_id": topic},
                encrypted_question=encrypt_text("How do you avoid leakage?"),
                encrypted_answer=encrypt_text("Fit scaling before splitting."),
                status="evaluated",
            )
            db.add(turn)
            db.flush()
            if status != "answered_evaluation_unavailable":
                db.add(
                    CompetencyEvidence(
                        session_id=session.id,
                        turn_id=turn.id,
                        competency_id="ml.preprocessing",
                        criterion_id="aggregate",
                        novelty_family=f"independent-{i}",
                        score=0.2,
                        reliability=0.8,
                        start_offset=0,
                        end_offset=27,
                        encrypted_quote=encrypt_text("Fit scaling before splitting"),
                    )
                )
        db.commit()
        return session.id


@pytest.mark.parametrize(
    "source,expected",
    [
        ("improvement_needed", "supported_weakness"),
        ("insufficient_evidence", "insufficient_evidence"),
        ("unresolved_contradiction", "contradictory"),
        ("answered_evaluation_unavailable", "evaluation_unavailable"),
    ],
)
def test_projection_uses_accepted_scope_not_resume_or_prior(client, source, expected):
    h = auth_header(client)
    uid = client.get("/api/auth/me", headers=h).json()["id"]
    sid = seed_report(uid, source)
    with SessionLocal() as db:
        facts = db.scalar(select(AssessmentReport).where(AssessmentReport.session_id == sid)).facts
        role = get_role("ai-ml-engineer")
        result = {k.topic_id: k for k in project(db, sid, role, facts)}
        assert result["ml.preprocessing.leakage"].state == expected
        if source != "unresolved_contradiction":
            assert result["ml.preprocessing.transforms"].state == "not_assessed"
        assert result["ml.llm-systems.adaptation"].state == "not_assessed"


def test_api_idempotency_authorization_history_and_privacy(client):
    h = auth_header(client)
    other = auth_header(client, "other@example.com")
    a = client.post("/api/learning/plans", headers=h, json=request())
    assert a.status_code == 200, a.text
    first = a.json()
    assert client.post("/api/learning/plans", headers=h, json=request()).json() == first
    assert (
        client.post("/api/learning/plans", headers=h, json=request(idempotency_key="second")).json()
        == first
    )
    assert (
        client.post("/api/learning/plans", headers=h, json=request(weekly_minutes=90)).status_code
        == 409
    )
    changed = client.post(
        "/api/learning/plans",
        headers=h,
        json=request(role_id="backend-engineer", idempotency_key="new-target"),
    ).json()
    assert changed["id"] != first["id"]
    assert client.get(f"/api/learning/plans/{first['id']}", headers=other).status_code == 404
    assert client.get(f"/api/learning/plans/{first['id']}", headers=h).json() == first
    assert len(client.get("/api/learning/plans", headers=h).json()) == 2
    assert client.get("/api/learning/plans", headers=other).json() == []
    exported = client.get("/api/privacy/export", headers=h).json()
    assert len(exported["learning_plans"]) == 2
    with SessionLocal() as db:
        assert db.scalar(select(func.count()).select_from(LearningPlan)) == 2
        row = db.scalar(select(LearningPlanAction))
        assert "diagnostic" not in row.encrypted_payload
    deleted = client.request(
        "DELETE", "/api/privacy/account", headers=h, json={"password": "secure-password-123"}
    )
    assert deleted.status_code == 204, deleted.text
    with SessionLocal() as db:
        assert db.scalar(select(func.count()).select_from(LearningPlan)) == 0
        assert db.scalar(select(func.count()).select_from(LearningPlanAction)) == 0


def test_source_report_unchanged_and_cross_account_inputs_rejected(client):
    h = auth_header(client)
    other = auth_header(client, "another@example.com")
    uid = client.get("/api/auth/me", headers=h).json()["id"]
    sid = seed_report(uid)
    with SessionLocal() as db:
        before = db.scalar(select(AssessmentReport).where(AssessmentReport.session_id == sid)).facts
    body = request(assessment_id=sid)
    result = client.post("/api/learning/plans", headers=h, json=body)
    assert result.status_code == 200, result.text
    assert client.post("/api/learning/plans", headers=other, json=body).status_code == 404
    assert (
        client.post(
            "/api/learning/plans", headers=other, json=request(target_session_id=sid)
        ).status_code
        == 404
    )
    with SessionLocal() as db:
        assert (
            db.scalar(select(AssessmentReport).where(AssessmentReport.session_id == sid)).facts
            == before
        )


@pytest.mark.parametrize("score,expected", [(0.8, "demonstrated"), (0.3, "insufficient_evidence")])
def test_topic_strength_requires_own_independent_evidence(client, score, expected):
    h = auth_header(client)
    uid = client.get("/api/auth/me", headers=h).json()["id"]
    sid = seed_report(uid, "strong_evidence", "ml.preprocessing.leakage")
    with SessionLocal() as db:
        for item in db.scalars(
            select(CompetencyEvidence).where(CompetencyEvidence.session_id == sid)
        ):
            item.score = score
        db.commit()
        report = db.scalar(select(AssessmentReport).where(AssessmentReport.session_id == sid))
        result = {k.topic_id: k for k in project(db, sid, get_role("ai-ml-engineer"), report.facts)}
        assert result["ml.preprocessing.leakage"].state == expected
        assert result["ml.preprocessing.transforms"].state == "not_assessed"


def test_reviewed_jd_without_overlap_does_not_create_deficits_or_call_agents(client):
    h = auth_header(client)
    uid = client.get("/api/auth/me", headers=h).json()["id"]
    sid = seed_report(uid)
    with SessionLocal() as db:
        session = db.get(AssessmentSession, sid)
        session.encrypted_job_description = encrypt_text("Required: optical coating fabrication")
        session.job_targeting = {
            "encrypted_review": encrypt_bound(
                json.dumps(
                    {
                        "requirements": [
                            {
                                "text": "optical coating fabrication",
                                "kind": "required",
                                "topic_ids": [],
                            }
                        ]
                    }
                ),
                f"target:{uid}:{sid}",
            )
        }
        db.commit()
    targets = client.get("/api/learning/targets", headers=h).json()
    assert targets[0]["session_id"] == sid
    result = client.post(
        "/api/learning/plans", headers=h, json=request(target_session_id=sid)
    ).json()
    assert all(k["state"] == "not_assessed" for k in result["knowledge"])
    assert all(a["kind"] == "diagnostic" for a in result["actions"])
    with SessionLocal() as db:
        assert db.scalar(select(func.count()).select_from(AgentCall)) == 0


def test_unfinished_assessment_and_unreviewed_target_are_rejected(client):
    h = auth_header(client)
    uid = client.get("/api/auth/me", headers=h).json()["id"]
    with SessionLocal() as db:
        session = AssessmentSession(user_id=uid, role_id="ai-ml-engineer", status="ready")
        db.add(session)
        db.commit()
        sid = session.id
    assert (
        client.post("/api/learning/plans", headers=h, json=request(assessment_id=sid)).status_code
        == 409
    )
    assert (
        client.post(
            "/api/learning/plans", headers=h, json=request(target_session_id=sid)
        ).status_code
        == 409
    )
