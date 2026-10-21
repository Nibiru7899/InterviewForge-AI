"""Stage 6 controlled accepted evidence and workflow tests, never human learning claims."""

import json
from pathlib import Path

import pytest
from app.application.learning_execution import process_pending
from app.infrastructure.database import SessionLocal
from app.infrastructure.models import (
    AssessmentReport,
    AssessmentSession,
    LearningActivity,
    LearningAttempt,
    LearningCycle,
    LearningJourney,
    LearningPlan,
    LearningReplanEvent,
    LearningTask,
    SessionCompetencyState,
)
from conftest import auth_header
from sqlalchemy import func, select
from test_learning import seed_report


def activity_fixture(user_id, topic="ml.python.arrays", state="supported_weakness"):
    """Construct a synthetic accepted-knowledge plan before it is exposed to a user."""
    from app.infrastructure.crypto import encrypt_bound
    from app.infrastructure.models import LearningCatalog, LearningPlanAction, new_id
    from app.learning.catalog import POLICY, VERSION, digest, nodes, snapshot
    from app.learning.planner import plan
    from app.learning.schemas import Knowledge

    knowledge = [
        Knowledge(
            topic_id=t,
            state=state if t == topic else "not_assessed",
            source_status="controlled-accepted-fixture",
        )
        for t in nodes()
        if t.startswith("ml.")
    ]
    content = plan("ai-ml-engineer", knowledge, 180, edges=())
    with SessionLocal() as db:
        if db.get(LearningCatalog, VERSION) is None:
            db.add(
                LearningCatalog(
                    version=VERSION, content_hash=digest(snapshot()), snapshot=snapshot()
                )
            )
            db.flush()
        plan_id = new_id()
        stored = {
            "content": content.model_dump(exclude={"actions"}),
            "inputs": {},
            "target_description": "AI / ML Engineer · synthetic accepted evidence",
        }
        db.add(
            LearningPlan(
                id=plan_id,
                user_id=user_id,
                catalog_version=VERSION,
                policy_version=POLICY,
                input_fingerprint=digest({"fixture": plan_id}),
                weekly_minutes=180,
                encrypted_snapshot=encrypt_bound(
                    json.dumps(stored), f"learning:{user_id}:{plan_id}:snapshot"
                ),
            )
        )
        db.flush()
        for i, action in enumerate(content.actions):
            db.add(
                LearningPlanAction(
                    plan_id=plan_id,
                    ordinal=i,
                    encrypted_payload=encrypt_bound(
                        action.model_dump_json(), f"learning:{user_id}:{plan_id}:action:{i}"
                    ),
                )
            )
        db.commit()
        return plan_id


def setup_journey(client, headers=None, **changes):
    headers = headers or auth_header(client)
    response = client.post(
        "/api/learning/plans",
        headers=headers,
        json={
            "role_id": "ai-ml-engineer",
            "weekly_minutes": 180,
            "idempotency_key": "stage6-plan-request",
            **changes,
        },
    )
    assert response.status_code == 200, response.text
    root = response.json()
    response = client.post(
        f"/api/learning/plans/{root['id']}/activate",
        headers=headers,
        json={"idempotency_key": "stage6-activate-request"},
    )
    assert response.status_code == 200, response.text
    return headers, root, response.json()


def test_no_assessment_activation_is_bounded_and_idempotent(client):
    h, root, journey = setup_journey(client)
    assert len(journey["tasks"]) == 2
    assert journey["plan"]["estimated_minutes"] == 30 < journey["weekly_minutes"]
    assert journey["remaining_minutes"] == 180
    same = client.post(
        f"/api/learning/plans/{root['id']}/activate",
        headers=h,
        json={"idempotency_key": "stage6-activate-request"},
    )
    assert same.status_code == 200 and same.json()["id"] == journey["id"]


def test_diagnostic_is_precisely_targeted_recoverable_and_cannot_be_self_completed(client):
    h, root, journey = setup_journey(client)
    task = journey["tasks"][0]
    request = {"idempotency_key": "diagnostic-request", "expected_revision": task["revision"]}
    url = f"/api/learning/tasks/{task['id']}/assessments"
    response = client.post(url, headers=h, json=request)
    assert response.status_code == 200, response.text
    started = response.json()
    task = next(t for t in started["tasks"] if t["id"] == task["id"])
    sid = task["session_id"]
    assert sid and started["reserved_minutes"] == 15
    repeat = client.post(url, headers=h, json=request)
    assert repeat.status_code == 200
    assert repeat.json()["reserved_minutes"] == 15
    with SessionLocal() as db:
        session = db.get(AssessmentSession, sid)
        assert session.learning_topic_id == task["action"]["topic_id"]
        assert session.learning_purpose == "learning_diagnostic"
        assert session.question_budget == 4 and session.time_budget_seconds == 720
        assert db.scalar(select(func.count()).select_from(LearningAttempt)) == 1
    live = client.post(f"/api/sessions/{sid}/start", headers=h)
    assert live.status_code == 200, live.text
    with SessionLocal() as db:
        from app.infrastructure.models import InterviewTurn

        turns = list(db.scalars(select(InterviewTurn).where(InterviewTurn.session_id == sid)))
        assert len(turns) == 1
        assert turns[0].assessment_objective["subtopic_id"] == task["action"]["topic_id"]
    denied = client.post(
        f"/api/learning/tasks/{task['id']}/activity",
        headers=h,
        json={
            "kind": "completed",
            "idempotency_key": "not-an-assessment",
            "expected_revision": task["revision"],
        },
    )
    assert denied.status_code == 409
    refreshed = client.get(f"/api/learning/journeys/{journey['id']}", headers=h).json()
    assert refreshed["reserved_minutes"] == 15


def test_unavailable_evaluation_releases_reservation_without_replanning(client):
    h, root, journey = setup_journey(client)
    task = journey["tasks"][0]
    start = client.post(
        f"/api/learning/tasks/{task['id']}/assessments",
        headers=h,
        json={"idempotency_key": "start-unavailable", "expected_revision": task["revision"]},
    ).json()
    sid = next(t["session_id"] for t in start["tasks"] if t["id"] == task["id"])
    client.post(f"/api/sessions/{sid}/start", headers=h)
    finished = client.post(f"/api/sessions/{sid}/finish", headers=h)
    assert finished.status_code == 200, finished.text
    view = client.get(f"/api/learning/journeys/{journey['id']}", headers=h).json()
    assert view["reserved_minutes"] == 0 and view["spent_minutes"] == 15
    assert next(t["state"] for t in view["tasks"] if t["id"] == task["id"]) == "unavailable"
    assert view["plan"]["id"] == journey["plan"]["id"]
    with SessionLocal() as db:
        assert db.scalar(select(func.count()).select_from(LearningReplanEvent)) == 0


def test_scope_attachment_replans_once_and_preserves_reports(client, monkeypatch):
    monkeypatch.setattr("app.api.learning.dispatch_learning", lambda: None)
    h, root, journey = setup_journey(client)
    uid = client.get("/api/auth/me", headers=h).json()["id"]
    sid = seed_report(uid)
    with SessionLocal() as db:
        original = db.scalar(
            select(AssessmentReport).where(AssessmentReport.session_id == sid)
        ).facts
    url = f"/api/learning/journeys/{journey['id']}/assessments"
    body = {"session_id": sid, "idempotency_key": "attach-explicit-report"}
    assert client.post(url, headers=h, json=body).status_code == 200
    assert client.post(url, headers=h, json=body).status_code == 200
    process_pending()
    process_pending()
    view = client.get(f"/api/learning/journeys/{journey['id']}", headers=h).json()
    assert view["plan"]["id"] != journey["plan"]["id"]
    assert view["changes"]["trigger_session_id"] == sid
    assert view["pending_replans"] == 0
    with SessionLocal() as db:
        assert db.scalar(select(func.count()).select_from(LearningReplanEvent)) == 1
        assert (
            db.scalar(select(AssessmentReport).where(AssessmentReport.session_id == sid)).facts
            == original
        )
    assert client.get(f"/api/learning/plans/{root['id']}", headers=h).json() == root


def test_cross_account_access_and_privacy_deletion(client):
    h, root, journey = setup_journey(client)
    other = auth_header(client, "other-stage6@example.com")
    assert (
        client.get(f"/api/learning/journeys?plan_id={root['id']}", headers=h).json()[0]["id"]
        == journey["id"]
    )
    assert (
        client.get(f"/api/learning/journeys?plan_id={journey['plan']['id']}", headers=h).json()[0][
            "id"
        ]
        == journey["id"]
    )
    assert client.get(f"/api/learning/journeys?plan_id={root['id']}", headers=other).json() == []
    assert client.get(f"/api/learning/journeys/{journey['id']}", headers=other).status_code == 404
    task = journey["tasks"][0]
    assert (
        client.post(
            f"/api/learning/tasks/{task['id']}/activity",
            headers=other,
            json={
                "kind": "reflection",
                "idempotency_key": "foreign-reflection",
                "expected_revision": 0,
            },
        ).status_code
        == 404
    )
    exported = client.get("/api/privacy/export", headers=h).json()
    assert exported["learning_execution"]["journeys"][0]["id"] == journey["id"]
    assert (
        client.request(
            "DELETE", "/api/privacy/account", headers=h, json={"password": "secure-password-123"}
        ).status_code
        == 204
    )
    process_pending()
    with SessionLocal() as db:
        for model in [LearningTask, LearningJourney, LearningCycle, LearningActivity]:
            assert db.scalar(select(func.count()).select_from(model)) == 0


def test_study_open_completion_correction_and_budget_do_not_change_ability(client):
    h = auth_header(client)
    uid = client.get("/api/auth/me", headers=h).json()["id"]
    pid = activity_fixture(uid)
    journey = client.post(
        f"/api/learning/plans/{pid}/activate",
        headers=h,
        json={"idempotency_key": "activate-study-fixture"},
    ).json()
    task = next(t for t in journey["tasks"] if t["action"]["kind"] == "remediation")

    def event(kind, key, **extra):
        nonlocal journey, task
        body = {
            "kind": kind,
            "idempotency_key": key,
            "expected_revision": task["revision"],
            **extra,
        }
        response = client.post(f"/api/learning/tasks/{task['id']}/activity", headers=h, json=body)
        assert response.status_code == 200, response.text
        journey = response.json()
        task = next(t for t in journey["tasks"] if t["id"] == task["id"])
        return body

    event("resource_opened", "resource-opened-key")
    assert journey["spent_minutes"] == 0 and task["state"] == "available"
    event("began", "begin-study-key")
    assert journey["reserved_minutes"] == 30
    event("time_correction", "record-five-minutes", minutes=5, notes="Synthetic reflection")
    assert journey["spent_minutes"] == 5
    body = event("completed", "complete-study-key")
    assert journey["spent_minutes"] == 30 and journey["reserved_minutes"] == 0
    assert task["state"] == "awaiting_assessment"
    assert (
        client.post(f"/api/learning/tasks/{task['id']}/activity", headers=h, json=body).json()[
            "spent_minutes"
        ]
        == 30
    )
    event("time_correction", "honest-budget-overrun", minutes=200)
    assert journey["overrun_minutes"] == 20 and journey["remaining_minutes"] == 0
    diagnostic = next(t for t in journey["tasks"] if t["action"]["kind"] == "diagnostic")
    assert (
        client.post(
            f"/api/learning/tasks/{diagnostic['id']}/assessments",
            headers=h,
            json={
                "idempotency_key": "exhausted-diagnostic",
                "expected_revision": diagnostic["revision"],
            },
        ).status_code
        == 409
    )
    with SessionLocal() as db:
        assert db.scalar(select(func.count()).select_from(SessionCompetencyState)) == 0
        assert db.scalar(select(func.count()).select_from(LearningReplanEvent)) == 0
    export = client.get("/api/privacy/export", headers=h).json()
    assert any(
        a["notes"] == "Synthetic reflection" for a in export["learning_execution"]["activity"]
    )
    new_week = client.post(
        f"/api/learning/plans/{journey['plan']['id']}/activate",
        headers=h,
        json={"new_week": True, "idempotency_key": "carry-study-next-week"},
    ).json()
    assert new_week["spent_minutes"] == 0 and new_week["remaining_minutes"] == 180
    assert not any(a["id"] == task["action"]["id"] for a in new_week["plan"]["actions"])


def test_target_switch_shares_budget_and_new_week_is_explicit(client):
    h, root, journey = setup_journey(client)
    task = journey["tasks"][0]
    client.post(
        f"/api/learning/tasks/{task['id']}/activity",
        headers=h,
        json={
            "kind": "time_correction",
            "minutes": 180,
            "expected_revision": 0,
            "idempotency_key": "spent-this-entire-week",
        },
    ).json()
    other_plan = client.post(
        "/api/learning/plans",
        headers=h,
        json={"role_id": "backend-engineer", "idempotency_key": "changed-target-plan"},
    ).json()
    changed = client.post(
        f"/api/learning/plans/{other_plan['id']}/activate",
        headers=h,
        json={"idempotency_key": "activate-changed-role"},
    ).json()
    assert changed["cycle_id"] == journey["cycle_id"]
    assert changed["remaining_minutes"] == 0 and changed["spent_minutes"] == 180
    assert (
        client.get(f"/api/learning/journeys/{journey['id']}", headers=h).json()["active"] is False
    )
    week = client.post(
        f"/api/learning/plans/{changed['plan']['id']}/activate",
        headers=h,
        json={"idempotency_key": "explicitly-start-next-week", "new_week": True},
    ).json()
    assert week["cycle_id"] != journey["cycle_id"] and week["remaining_minutes"] == 180
    assert week["plan"]["id"] != changed["plan"]["id"]


@pytest.mark.parametrize("scenario", ["normal_operation", "changed_constraints", "edge_case"])
def test_transfer_catalog_has_separate_scenarios_and_valid_objectives(scenario):
    from app.application.interviews import _objective_question, _questions_for_session
    from app.assessment.objectives import METHODS, Objective, validate_objective
    from app.learning.exercises import EXERCISES
    from app.learning.transfer import CASES
    from app.roles.catalog import get_role

    role = get_role("ai-ml-engineer")
    references = _questions_for_session(AssessmentSession(role_id=role.id, mode="adaptive_role"))
    failures = []
    for c in role.competencies:
        for topic in c.subtopics:
            assert CASES[topic.id] != EXERCISES[topic.id]
            reference = next(q for q in references if q.primary_competency_id == c.id)
            for method in METHODS:
                objective = Objective(
                    c.id, topic, method, scenario, 0.35, "switch_competency", None
                )
                question = _objective_question(
                    reference, objective, None, learning_purpose="learning_reassessment"
                )
                errors = validate_objective(question.template, objective, None)
                if errors:
                    failures.append((topic.id, method, errors))
    assert not failures, failures


def test_unavailable_resource_blocks_begin_without_fabricating_evidence(client, monkeypatch):
    from dataclasses import replace

    from app.application import learning_execution

    h = auth_header(client)
    uid = client.get("/api/auth/me", headers=h).json()["id"]
    pid = activity_fixture(uid)
    view = client.post(
        f"/api/learning/plans/{pid}/activate",
        headers=h,
        json={"idempotency_key": "activate-resource-block"},
    ).json()
    task = next(t for t in view["tasks"] if t["action"]["kind"] == "remediation")
    monkeypatch.setattr(
        learning_execution,
        "RESOURCES",
        tuple(
            replace(r, available=False) if r.id == task["action"]["resource_id"] else r
            for r in learning_execution.RESOURCES
        ),
    )
    blocked = client.get(f"/api/learning/journeys/{view['id']}", headers=h).json()
    current = next(t for t in blocked["tasks"] if t["id"] == task["id"])
    assert not current["eligible"] and current["state"] == "unavailable"
    response = client.post(
        f"/api/learning/tasks/{task['id']}/activity",
        headers=h,
        json={
            "kind": "began",
            "idempotency_key": "begin-missing-resource",
            "expected_revision": current["revision"],
        },
    )
    assert response.status_code == 409
    assert blocked["spent_minutes"] == 0 and blocked["reserved_minutes"] == 0


@pytest.mark.parametrize(
    "later_state",
    ["insufficient_evidence", "evaluation_unavailable", "supported_weakness", "demonstrated"],
)
def test_linked_projection_preserves_or_explains_prior_evidence(client, monkeypatch, later_state):
    from app.application.learning_execution import projected_knowledge
    from app.infrastructure.models import User
    from app.learning.schemas import Knowledge

    h = auth_header(client)
    uid = client.get("/api/auth/me", headers=h).json()["id"]
    pid = activity_fixture(uid, state="demonstrated")
    view = client.post(
        f"/api/learning/plans/{pid}/activate",
        headers=h,
        json={"idempotency_key": "activate-preservation"},
    ).json()
    sid = seed_report(uid)
    with SessionLocal() as db:
        db.add(
            LearningReplanEvent(
                journey_id=view["id"], session_id=sid, fingerprint="preservation-fixture"
            )
        )
        db.commit()
        monkeypatch.setattr(
            "app.application.learning_execution.project",
            lambda *args: [
                Knowledge(
                    topic_id="ml.python.arrays",
                    state=later_state,
                    evidence_ids=["later-accepted-id"],
                    source_status="controlled-fixture",
                )
            ],
        )
        result = projected_knowledge(db, db.get(User, uid), db.get(LearningJourney, view["id"]))
    item = next(k for k in result if k.topic_id == "ml.python.arrays")
    if later_state in {"evaluation_unavailable", "insufficient_evidence"}:
        assert item.state == "demonstrated"
        assert any("retained" in limit for limit in item.limitations)
    else:
        assert item.state == later_state
        if later_state == "supported_weakness":
            assert any("Earlier strong evidence" in limit for limit in item.limitations)


def test_no_fresh_objective_returns_unavailable_without_empty_session(client, monkeypatch):
    from fastapi import HTTPException

    h, _, view = setup_journey(client)
    task = view["tasks"][0]

    def exhausted(*args, **kwargs):
        raise HTTPException(409, "No valid fresh objective")

    monkeypatch.setattr("app.application.interviews._create_next_turn", exhausted)
    result = client.post(
        f"/api/learning/tasks/{task['id']}/assessments",
        headers=h,
        json={"idempotency_key": "freshness-exhausted", "expected_revision": task["revision"]},
    )
    assert result.status_code == 200, result.text
    assert (
        next(t for t in result.json()["tasks"] if t["id"] == task["id"])["state"] == "unavailable"
    )
    with SessionLocal() as db:
        assert db.scalar(select(func.count()).select_from(AssessmentSession)) == 0
        assert db.scalar(select(func.count()).select_from(LearningAttempt)) == 0


def test_late_event_cannot_replace_selected_role_or_publish_after_deletion(client, monkeypatch):
    monkeypatch.setattr("app.api.learning.dispatch_learning", lambda: None)
    h, _, initial = setup_journey(client)
    uid = client.get("/api/auth/me", headers=h).json()["id"]
    sid = seed_report(uid)
    client.post(
        f"/api/learning/journeys/{initial['id']}/assessments",
        headers=h,
        json={"session_id": sid, "idempotency_key": "late-report-event"},
    )
    root = client.post(
        "/api/learning/plans",
        headers=h,
        json={
            "role_id": "backend-engineer",
            "weekly_minutes": 180,
            "idempotency_key": "new-selected-role",
        },
    ).json()
    current = client.post(
        f"/api/learning/plans/{root['id']}/activate",
        headers=h,
        json={"idempotency_key": "switch-selected-role"},
    ).json()
    process_pending()
    assert (
        client.get(f"/api/learning/journeys/{current['id']}", headers=h).json()["plan"]
        == current["plan"]
    )
    with SessionLocal() as db:
        assert db.scalar(select(LearningReplanEvent)).status == "superseded"
    pending_sid = seed_report(uid)
    client.post(
        f"/api/learning/journeys/{initial['id']}/assessments",
        headers=h,
        json={"session_id": pending_sid, "idempotency_key": "delete-with-pending-event"},
    )
    with SessionLocal() as db:
        assert (
            db.scalar(
                select(func.count())
                .select_from(LearningReplanEvent)
                .where(LearningReplanEvent.status == "pending")
            )
            == 1
        )
    client.request(
        "DELETE", "/api/privacy/account", headers=h, json={"password": "secure-password-123"}
    )
    process_pending()
    with SessionLocal() as db:
        assert db.scalar(select(func.count()).select_from(LearningReplanEvent)) == 0


def test_active_assessment_time_correction_converts_only_remaining_reservation(client):
    h, _, view = setup_journey(client)
    task = view["tasks"][0]
    started = client.post(
        f"/api/learning/tasks/{task['id']}/assessments",
        headers=h,
        json={"idempotency_key": "correct-active-start", "expected_revision": task["revision"]},
    ).json()
    active = next(t for t in started["tasks"] if t["id"] == task["id"])
    corrected = client.post(
        f"/api/learning/tasks/{task['id']}/activity",
        headers=h,
        json={
            "kind": "time_correction",
            "minutes": 7,
            "idempotency_key": "correct-active-time",
            "expected_revision": active["revision"],
        },
    ).json()
    assert corrected["spent_minutes"] == 7 and corrected["reserved_minutes"] == 8
    sid = active["session_id"]
    assert client.post(f"/api/sessions/{sid}/start", headers=h).status_code == 200
    assert client.post(f"/api/sessions/{sid}/finish", headers=h).status_code == 200
    final = client.get(f"/api/learning/journeys/{view['id']}", headers=h).json()
    assert final["spent_minutes"] == 15 and final["reserved_minutes"] == 0


@pytest.mark.parametrize("quote_valid", [False, True])
def test_historical_semantic_resolution_is_exact_and_append_only(client, monkeypatch, quote_valid):
    from app.agents.contracts import ConflictResolution, EvaluatorOutput
    from app.application.contradictions import reconcile_evidence
    from app.infrastructure.crypto import encrypt_text
    from app.infrastructure.models import CompetencyEvidence, EvidenceContradiction, InterviewTurn

    monkeypatch.setattr("app.api.learning.dispatch_learning", lambda: None)
    h = auth_header(client)
    uid = client.get("/api/auth/me", headers=h).json()["id"]
    source = seed_report(uid, "unresolved_contradiction", "ml.python.arrays")
    with SessionLocal() as db:
        evidence = list(
            db.scalars(select(CompetencyEvidence).where(CompetencyEvidence.session_id == source))
        )
        for row in evidence:
            row.competency_id = "ml.python"
        conflict = EvidenceContradiction(
            session_id=source,
            competency_id="ml.python",
            evidence_a_id=evidence[0].id,
            evidence_b_id=evidence[1].id,
            encrypted_conflict_summary=encrypt_text("Synthetic semantic conflict"),
        )
        db.add(conflict)
        db.commit()
        conflict_id = conflict.id
    pid = activity_fixture(uid, state="contradictory")
    view = client.post(
        f"/api/learning/plans/{pid}/activate",
        headers=h,
        json={"idempotency_key": "activate-conflict-journey"},
    ).json()
    client.post(
        f"/api/learning/journeys/{view['id']}/assessments",
        headers=h,
        json={"session_id": source, "idempotency_key": "link-conflict-scope"},
    )
    task = next(t for t in view["tasks"] if t["action"]["topic_id"] == "ml.python.arrays")
    started = client.post(
        f"/api/learning/tasks/{task['id']}/assessments",
        headers=h,
        json={"idempotency_key": "resolve-conflict-attempt", "expected_revision": task["revision"]},
    )
    assert started.status_code == 200, started.text
    sid = next(t["session_id"] for t in started.json()["tasks"] if t["id"] == task["id"])
    answer = "A writable slice shares storage; an explicit copy isolates later mutation."
    with SessionLocal() as db:
        turn = InterviewTurn(
            session_id=sid,
            sequence=0,
            question_id="synthetic-resolution",
            question_version="v1",
            primary_competency_id="ml.python",
            assessment_objective={"subtopic_id": "ml.python.arrays"},
            question_intent="resolve_contradiction",
            encrypted_question=encrypt_text("Explain ownership"),
            encrypted_answer=encrypt_text(answer),
            status="evaluated",
        )
        db.add(turn)
        db.flush()
        db.add(
            CompetencyEvidence(
                session_id=sid,
                turn_id=turn.id,
                competency_id="ml.python",
                criterion_id="aggregate",
                novelty_family="resolution",
                score=1,
                reliability=1,
                start_offset=0,
                end_offset=len(answer),
                encrypted_quote=encrypt_text(answer),
            )
        )
        evaluation = EvaluatorOutput(
            criteria=[],
            reliability=1,
            conflict_resolutions=[
                ConflictResolution(
                    conflict_id=conflict_id,
                    reconciled=True,
                    start_offset=0,
                    end_offset=len(answer),
                    quote=answer if quote_valid else "Incorrect exact quote",
                )
            ],
        )
        reconcile_evidence(db, turn, evaluation, answer)
        db.commit()
        assert db.get(EvidenceContradiction, conflict_id).status == "OPEN"
        resolutions = list(
            db.scalars(select(LearningActivity).where(LearningActivity.kind == "conflict_resolved"))
        )
        assert len(resolutions) == int(quote_valid)


@pytest.mark.parametrize("score", [0.2, 1.0])
def test_complete_study_reassessment_and_automatic_replan(client, monkeypatch, score):
    from app.application.operations import drain_operations

    from tests.test_phase2_operations import OperationalAgents, post_job, wait_ready

    fake = OperationalAgents()
    fake.score = score
    for module in ["profiles", "interviews", "reports"]:
        monkeypatch.setattr(f"app.application.{module}.get_agent_adapter", lambda: fake)
    h = auth_header(client)
    client.put("/api/consent", headers=h, json={"hosted_processing": True})
    uid = client.get("/api/auth/me", headers=h).json()["id"]
    pid = activity_fixture(uid)
    original = client.get(f"/api/learning/plans/{pid}", headers=h).json()
    view = client.post(
        f"/api/learning/plans/{pid}/activate",
        headers=h,
        json={"idempotency_key": "activate-real-workflow"},
    ).json()
    for kind in ["remediation", "exercise"]:
        task = next(t for t in view["tasks"] if t["action"]["kind"] == kind)
        result = client.post(
            f"/api/learning/tasks/{task['id']}/activity",
            headers=h,
            json={
                "kind": "completed",
                "idempotency_key": "complete-" + kind,
                "expected_revision": task["revision"],
                "notes": "Synthetic self-reported activity",
            },
        )
        assert result.status_code == 200, result.text
        view = result.json()
    task = next(t for t in view["tasks"] if t["action"]["kind"] == "planned_reassessment")
    started = client.post(
        f"/api/learning/tasks/{task['id']}/assessments",
        headers=h,
        json={
            "idempotency_key": "begin-independent-reassessment",
            "expected_revision": task["revision"],
        },
    )
    assert started.status_code == 200, started.text
    view = started.json()
    sid = next(t["session_id"] for t in view["tasks"] if t["id"] == task["id"])
    op = post_job(client, h, sid, "start", "start-learning-operation")
    wait_ready(client, h, sid, op)
    answers = [
        "The calibration dimensions align from the right. I would trace each axis of the "
        "sensor batch and compare the output shape against the expected sample count.",
        "A slice may share its parent's storage. I would isolate a writable copy and "
        "verify that normalizing it leaves the original input unchanged.",
        "I would compare an out-of-place operation against allocating independent arrays. "
        "The memory ceiling and the lifetime of shared buffers determine the choice.",
        "A regression check should keep a snapshot of sentinel inputs and test whether "
        "a later transformation changes them; allocation measurements expose hidden copies.",
    ]
    transcript = []
    for i, answer in enumerate(answers):
        live = client.get(f"/api/sessions/{sid}/live", headers=h).json()
        if live["status"] == "completed":
            break
        assert live["turn"]
        transcript.append({"question": live["turn"]["question"], "synthetic_answer": answer})
        op = post_job(client, h, sid, "answer", f"learning-answer-{i}", answer)
        wait_ready(client, h, sid, op)
    live = client.get(f"/api/sessions/{sid}/live", headers=h).json()
    if live["status"] != "completed":
        op = post_job(client, h, sid, "finish", "finish-learning-operation")
        wait_ready(client, h, sid, op)
    drain_operations()
    process_pending()
    result = client.get(f"/api/learning/journeys/{view['id']}", headers=h).json()
    report = client.get(f"/api/sessions/{sid}/report", headers=h).json()
    assert result["plan"]["id"] != view["plan"]["id"]
    assert result["spent_minutes"] == 75 and result["reserved_minutes"] == 0
    knowledge = next(k for k in result["plan"]["knowledge"] if k["topic_id"] == "ml.python.arrays")
    assert knowledge["state"] == ("demonstrated" if score == 1.0 else "supported_weakness"), (
        knowledge
    )
    assert client.get(f"/api/learning/plans/{pid}", headers=h).json() == original
    assert (
        client.get(f"/api/learning/sessions/{sid}/origin", headers=h).json()["journey_id"]
        == view["id"]
    )
    destination = Path("docs/verification/stage6/replays")
    destination.mkdir(parents=True, exist_ok=True)
    (destination / f"reassessment-{score}.json").write_text(
        json.dumps(
            {
                "provenance": "Fake-provider assigned scores; not model/human learning quality",
                "transcript": transcript,
                "report": report,
                "journey": result,
            },
            indent=2,
        )
    )
