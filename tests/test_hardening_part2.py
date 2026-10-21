import json
from datetime import timedelta

import pytest
from app.infrastructure.database import SessionLocal
from app.infrastructure.models import (
    AssessmentSession,
    InterviewOperation,
    InterviewTurn,
    User,
    now,
)
from sqlalchemy import event, select, text
from test_hardening_part1 import migrated_client, migration_database, seed_context  # noqa: F401
from test_phase2_operations import setup


def test_project_context_is_frozen_after_edit(request, monkeypatch):
    from app.application.interviews import _project_context
    from app.application.reports import _facts

    client = request.getfixturevalue("migrated_client")
    headers, sid, _, rid, pid = setup(client, monkeypatch, combined=True)
    original = client.get(f"/api/resumes/{rid}/projects", headers=headers).json()[0]
    changed = {**original, "name": "Changed project", "contribution": "Changed contribution"}
    assert (
        client.patch(
            f"/api/resumes/{rid}/projects/{pid}", headers=headers, json=changed
        ).status_code
        == 200
    )
    with SessionLocal() as db:
        session = db.get(AssessmentSession, sid)
        assert _project_context(db, session)["name"] == original["name"]
        assert _facts(db, session)["project"]["contribution"] == original["contribution"]
    assert (
        client.post(f"/api/resumes/{rid}/projects/{pid}/confirm", headers=headers).status_code
        == 200
    )
    with SessionLocal() as db:
        session = db.get(AssessmentSession, sid)
        assert _project_context(db, session)["name"] == original["name"]
        assert "Changed project" not in json.dumps(_facts(db, session)["project"])


def test_snapshot_revision_new_sessions_export_and_isolation(request, monkeypatch):
    from app.application.project_context import session_project
    from app.infrastructure.crypto import decrypt_bound
    from conftest import auth_header

    client = request.getfixturevalue("migrated_client")
    headers, sid, _, rid, pid = setup(client, monkeypatch, combined=True)
    original = client.get(f"/api/resumes/{rid}/projects", headers=headers).json()[0]
    assert client.post(f"/api/sessions/{sid}/start", headers=headers).status_code == 200
    updated = {**original, "name": "Synthetic new project"}
    client.patch(f"/api/resumes/{rid}/projects/{pid}", headers=headers, json=updated)
    client.post(f"/api/resumes/{rid}/projects/{pid}/confirm", headers=headers)
    newer = client.post(
        "/api/sessions",
        headers=headers,
        json={"resume_id": rid, "project_id": pid, "mode": "project_deep_dive"},
    ).json()["id"]
    with SessionLocal() as db:
        old = db.get(AssessmentSession, sid)
        assert session_project(db, old)["name"] == "Atlas"
        assert (
            session_project(db, db.get(AssessmentSession, newer))["name"] == "Synthetic new project"
        )
        ciphertext = old.encrypted_project_snapshot
        assert "Atlas" not in ciphertext
        with pytest.raises(ValueError):
            decrypt_bound(ciphertext, f"project:{old.user_id}:{newer}:{pid}")
    question = client.get(f"/api/sessions/{sid}/live", headers=headers).json()["turn"]["id"]
    assert (
        client.get(f"/api/revision/questions/{question}", headers=headers).json()["display_title"]
        == "Atlas"
    )
    exported = client.get("/api/privacy/export", headers=headers).json()
    assert (
        next(item for item in exported["sessions"] if item["id"] == sid)["project_context"]["name"]
        == "Atlas"
    )
    other = auth_header(client, "synthetic-other@example.com")
    assert client.get(f"/api/sessions/{sid}", headers=other).status_code == 404
    assert client.get(f"/api/revision/questions/{question}", headers=other).status_code == 404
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
        assert db.get(AssessmentSession, sid) is None


def test_queue_saturation_rejects_before_answer_persistence(request, monkeypatch):
    from app.application import operations

    client = request.getfixturevalue("migrated_client")
    headers, sid, _, rid, _ = setup(client, monkeypatch)
    live = client.post(f"/api/sessions/{sid}/start", headers=headers).json()
    queued_sid = client.post(
        "/api/sessions", headers=headers, json={"resume_id": rid, "role_id": "backend-engineer"}
    ).json()["id"]
    monkeypatch.setattr("app.api.routes.dispatch", lambda _: None)
    monkeypatch.setattr(operations, "MAX_PENDING_OPERATIONS", 1)
    body = {"kind": "start", "idempotency_key": "queue-synthetic"}
    accepted = client.post(f"/api/sessions/{queued_sid}/operations", headers=headers, json=body)
    assert accepted.status_code == 202
    assert accepted.json()["phase"] == "queued"
    assert (
        client.post(f"/api/sessions/{queued_sid}/operations", headers=headers, json=body).json()[
            "id"
        ]
        == accepted.json()["id"]
    )
    rejected = client.post(
        f"/api/sessions/{sid}/operations",
        headers=headers,
        json={
            "kind": "answer",
            "idempotency_key": "answer-synthetic",
            "answer": "Synthetic answer.",
        },
    )
    assert rejected.status_code == 429 and rejected.headers["retry-after"] == "5"
    with SessionLocal() as db:
        turn = db.get(InterviewTurn, live["turn"]["id"])
        assert turn.status == "asked" and turn.encrypted_answer is None
        assert db.get(AssessmentSession, sid).active_started_at is not None


def test_expired_queued_answer_is_durable_and_retry_uses_new_queue_time(request, monkeypatch):
    from app.application import operations
    from app.infrastructure.crypto import decrypt_text

    client = request.getfixturevalue("migrated_client")
    headers, sid, fake, _, _ = setup(client, monkeypatch)
    live = client.post(f"/api/sessions/{sid}/start", headers=headers).json()
    monkeypatch.setattr("app.api.routes.dispatch", lambda _: None)
    accepted = client.post(
        f"/api/sessions/{sid}/operations",
        headers=headers,
        json={
            "kind": "answer",
            "idempotency_key": "expired-synthetic",
            "answer": "Synthetic durable answer.",
        },
    ).json()
    with SessionLocal() as db:
        op = db.get(InterviewOperation, accepted["id"])
        assert op.lease_expires_at is None and op.lease_owner is None
        op.queued_at = now() - timedelta(seconds=121)
        created = op.created_at
        db.commit()
    before = len(fake.calls)
    operations.run_operation(accepted["id"])
    assert len(fake.calls) == before
    status = client.get(f"/api/sessions/{sid}/operations/{accepted['id']}", headers=headers).json()
    assert status["status"] == "failed" and status["retryable"]
    with SessionLocal() as db:
        turn = db.get(InterviewTurn, live["turn"]["id"])
        assert decrypt_text(turn.encrypted_answer) == "Synthetic durable answer."
        assert db.get(AssessmentSession, sid).active_started_at is None
    assert (
        client.post(
            f"/api/sessions/{sid}/operations/{accepted['id']}/retry", headers=headers
        ).status_code
        == 202
    )
    with SessionLocal() as db:
        op = db.get(InterviewOperation, accepted["id"])
        assert op.created_at == created and op.queued_at is not None
    operations.run_operation(accepted["id"])
    assert (
        client.get(f"/api/sessions/{sid}/operations/{accepted['id']}", headers=headers).json()[
            "status"
        ]
        == "ready"
    )


def test_nested_deadlines_cannot_extend_outer(monkeypatch):
    from app.agents.deepseek import AgentRole, deadline_seconds, shared_deadline

    current = [100.0]
    monkeypatch.setattr("app.agents.deepseek.time.monotonic", lambda: current[0])
    with shared_deadline(2):
        with shared_deadline(30):
            assert deadline_seconds(AgentRole.REPORT) == 2
            current[0] += 2
            assert deadline_seconds(AgentRole.EVALUATOR) == 0


def test_transport_capacity_does_not_enqueue_more_calls(monkeypatch):
    from app.agents.deepseek import AgentRole
    from app.orchestration import workflow

    slots = workflow._transport_slots
    for _ in range(16):
        assert slots.acquire(False)
    try:
        invoked = []
        result = workflow._node(
            {"agent": AgentRole.INTERVIEWER.value, "result": None},
            {"configurable": {"invoke": lambda: invoked.append(True)}},
        )
        assert result["result"].failure_code == "transport_busy" and not invoked
        assert result["result"].request_count == 0
    finally:
        for _ in range(16):
            slots.release()


def test_revision_query_count_is_constant_with_more_turns(request, monkeypatch):
    from app.application.revision import list_revision, revision_payload
    from app.infrastructure.crypto import encrypt_text

    client = request.getfixturevalue("migrated_client")
    headers, sid, _, _, _ = setup(client, monkeypatch, combined=True)
    client.post(f"/api/sessions/{sid}/start", headers=headers)
    with SessionLocal() as db:
        session = db.get(AssessmentSession, sid)
        user = db.get(User, session.user_id)
        statements = []
        engine = db.get_bind()

        def count(*args):
            statements.append(args[2])

        event.listen(engine, "before_cursor_execute", count)
        try:
            arguments = (db, user, None, None, None, None, None, None, False, 100, 0)
            one = list_revision(*arguments)
            first_count = len(statements)
            for number in range(2, 12):
                db.add(
                    InterviewTurn(
                        session_id=sid,
                        sequence=number,
                        question_id=f"synthetic-{number}",
                        question_version="v2",
                        primary_competency_id="backend.api",
                        encrypted_question=encrypt_text(f"Synthetic question {number}?"),
                    )
                )
            db.commit()
            session.status = "completed"
            db.commit()
            statements.clear()
            many = list_revision(*arguments)
            assert len(one) == 1 and len(many) == 11
            optimized_count = len(statements)
            assert optimized_count == first_count == 4
            statements.clear()
            # Reproduce the former per-row loading path without reverting live code.
            rows = db.execute(
                select(InterviewTurn, AssessmentSession)
                .join(AssessmentSession)
                .where(AssessmentSession.user_id == user.id)
            ).all()
            legacy = [revision_payload(db, turn, saved_session) for turn, saved_session in rows]
            assert len(legacy) == 11 and len(statements) == 34
            assert [item.turn_id for item in many] == [
                item.turn_id
                for item in sorted(
                    legacy, key=lambda item: (-item.asked_at.timestamp(), item.turn_id)
                )
            ]
        finally:
            event.remove(engine, "before_cursor_execute", count)


def test_readiness_requires_compatible_migrations(request):
    client = request.getfixturevalue("migrated_client")
    assert client.get("/readiness").json()["schema"] == "compatible"
    with SessionLocal() as db:
        db.execute(text("UPDATE alembic_version SET version_num='0012_integrity_signals_consent'"))
        db.commit()
    result = client.get("/readiness").json()
    assert result["database"] == "available" and result["ready"] is False


def test_security_size_headers_and_auth_rate_limit(request, monkeypatch):
    from app.api import security_boundary
    from app.config import get_settings
    from cryptography.fernet import Fernet

    client = request.getfixturevalue("migrated_client")
    monkeypatch.setattr(security_boundary, "MAX_REQUEST_BYTES", 8)
    large = client.post("/api/auth/register", content=b"a" * 9)
    assert large.status_code == 413
    assert large.headers["x-content-type-options"] == "nosniff"
    monkeypatch.setattr(security_boundary, "MAX_REQUEST_BYTES", 16 * 1024 * 1024)
    monkeypatch.setenv("INTERVIEWFORGE_ENVIRONMENT", "production")
    monkeypatch.setenv("INTERVIEWFORGE_ALLOWED_HOSTS", '["testserver"]')
    monkeypatch.setenv(
        "INTERVIEWFORGE_DATABASE_URL",
        "postgresql+psycopg://synthetic:synthetic-safe@db/interviewforge",
    )
    monkeypatch.setenv("INTERVIEWFORGE_SESSION_SECRET", "s" * 32)
    monkeypatch.setenv("INTERVIEWFORGE_FERNET_KEY", Fernet.generate_key().decode())
    get_settings.cache_clear()
    security_boundary._attempts.clear()
    monkeypatch.setattr(security_boundary, "AUTH_LIMIT", 2)
    body = {"email": "synthetic@example.com", "password": "secure-password-123"}
    assert client.post("/api/auth/login", json=body).status_code == 401
    assert client.post("/api/auth/login", json=body).status_code == 401
    throttled = client.post("/api/auth/login", json=body)
    assert throttled.status_code == 429 and throttled.headers["retry-after"] == "60"
    assert client.get("/health", headers={"Host": "untrusted.example"}).status_code == 400
    assert client.get("/docs").status_code == 404
    security_boundary._attempts.clear()


@pytest.mark.parametrize("confirmed", [True, False])
def test_historical_snapshot_upgrade_locks_known_or_unavailable_context(
    tmp_path, monkeypatch, confirmed
):
    from alembic import command
    from alembic.config import Config
    from app.application.project_context import session_project
    from app.infrastructure.crypto import encrypt_text
    from app.infrastructure.models import ResumeProject
    from sqlalchemy.orm import Session

    engine = migration_database(tmp_path, monkeypatch, "0012_integrity_signals_consent")
    seed_context(engine)
    with engine.begin() as connection:
        connection.execute(
            ResumeProject.__table__.insert().values(
                id="p",
                resume_version_id="v",
                encrypted_payload=encrypt_text(json.dumps({"name": "Legacy context"})),
                is_confirmed=confirmed,
            )
        )
        connection.execute(
            text("UPDATE assessment_sessions SET selected_project_id='p' WHERE id='s'")
        )
    command.upgrade(Config("alembic.ini"), "head")
    with Session(engine) as db:
        session = db.get(AssessmentSession, "s")
        context = session_project(db, session)
        assert bool(context) == confirmed
        if context:
            assert context["name"] == "Legacy context"
            assert context["snapshot_origin"] == "legacy_current_at_upgrade"
        project = db.get(ResumeProject, "p")
        project.encrypted_payload = encrypt_text(json.dumps({"name": "Later edit"}))
        project.is_confirmed = True
        db.commit()
        assert session_project(db, session) == context
    engine.dispose()


def test_candidate_history_is_loaded_once_during_fallback_search(request, monkeypatch):
    from app.application import interviews

    client = request.getfixturevalue("migrated_client")
    headers, sid, _, _, _ = setup(client, monkeypatch)
    loaded = []
    original_history = interviews._candidate_question_history

    def history(*args):
        loaded.append(True)
        return original_history(*args)

    original_validation = interviews._question_validation
    validations = []

    def validate(*args):
        validations.append(True)
        return (
            (False, ["synthetic_rejection"])
            if len(validations) <= 2
            else original_validation(*args)
        )

    monkeypatch.setattr(interviews, "_candidate_question_history", history)
    monkeypatch.setattr(interviews, "_question_validation", validate)
    response = client.post(f"/api/sessions/{sid}/start", headers=headers)
    assert response.status_code == 200 and response.json()["turn"]
    assert len(loaded) == 1 and len(validations) > 2


def test_screening_completion_does_not_claim_target_or_a_verified_gap():
    from app.application.reports import _competency_fact
    from app.assessment.skill_state import SkillState
    from app.infrastructure.crypto import encrypt_text
    from app.infrastructure.models import CompetencyEvidence, SessionCompetencyState

    skill = SkillState("synthetic", 1.0)
    skill.apply_evidence(1.0, 1.0, "a")
    skill.apply_evidence(1.0, 1.0, "b")
    state = SessionCompetencyState(
        competency_id="synthetic",
        mastery=skill.mastery,
        uncertainty=skill.uncertainty,
        evidence_count=2,
        independent_evidence_count=2,
        contradiction_count=0,
        completed=True,
        role_importance=1.0,
    )
    evidence = [
        CompetencyEvidence(
            novelty_family=family,
            score=1.0,
            reliability=1.0,
            encrypted_quote=encrypt_text(f"Synthetic validated {family} example."),
        )
        for family in ("a", "b")
    ]
    fact = _competency_fact(
        state,
        name="Synthetic",
        target=0.85,
        minimum_evidence=2,
        project_mode=False,
        evidence=evidence,
        signals={"gaps": [], "misconceptions": [], "contradictions": []},
    )
    assert state.mastery == pytest.approx(0.755) and state.uncertainty == 0.25
    # Two perfect independent answers are strong evidence and never a verified gap.
    assert fact["status"] == "strong_evidence" and fact["reliable_gap"] is None
    assert fact["evidence_screening_complete"] is True
    assert "not proof" in fact["completion_scope"]
    assert "harder" in fact["next_practice"]


@pytest.mark.parametrize("password", ["interviewforge", "postgres", "interview%66orge"])
def test_production_configuration_rejects_default_database_credentials(password):
    from app.config import Settings
    from cryptography.fernet import Fernet
    from pydantic import ValidationError

    with pytest.raises(ValidationError, match="non-default database credentials"):
        Settings(
            _env_file=None,
            environment="production",
            fernet_key=Fernet.generate_key().decode(),
            session_secret="s" * 32,
            allowed_hosts=["localhost"],
            database_url=f"postgresql+psycopg://interviewforge:{password}@db/interviewforge",
        )
