"""Two-account security boundaries with disposable, synthetic persistence only."""

import pytest
from app.application import candidate_context, interviews, operations, reports, revision, voice
from app.application.learning import owned_session
from app.application.research import study_export
from app.auth.security import create_access_token, read_access_token
from app.infrastructure.crypto import decrypt_bound, encrypt_bound, encrypt_text
from app.infrastructure.database import SessionLocal
from app.infrastructure.models import AssessmentSession, InterviewTurn, Resume, User
from app.main import app
from fastapi import HTTPException
from sqlalchemy import select

from tests.conftest import auth_header


def test_every_api_route_explicitly_requires_auth_except_registration_and_login():
    # OpenAPI resolves lazy included routers in the installed FastAPI version.
    routes = {
        path: methods
        for path, methods in app.openapi()["paths"].items()
        if path.startswith("/api/")
    }
    assert len(routes) >= 40
    for path, methods in routes.items():
        for operation in methods.values():
            assert operation.get("security") == [{"HTTPBearer": []}] or path in {
                "/api/auth/login",
                "/api/auth/register",
            }, path


def test_foreign_session_and_resume_route_matrix_rejects_before_state_or_body_use(client):
    owner = auth_header(client, "stage8b-owner@example.com")
    other = auth_header(client, "stage8b-other@example.com")
    session = client.post(
        "/api/sessions", headers=owner, json={"role_id": "backend-engineer"}
    ).json()
    sid = session["id"]
    with SessionLocal() as db:
        uid = db.scalar(select(User.id).where(User.email == "stage8b-owner@example.com"))
        resume = Resume(
            user_id=uid,
            original_filename="private.pdf",
            mime_type="application/pdf",
            encrypted_redacted_text=encrypt_text("PRIVATE-OWNER-ONLY"),
        )
        db.add(resume)
        db.commit()
        rid = resume.id
    checks = [
        ("GET", f"/api/sessions/{sid}{suffix}", None)
        for suffix in (
            "",
            "/live",
            "/report",
            "/skill-gaps",
            "/research-export",
            "/operations/current",
            "/operations/foreign-operation",
            "/transcriptions/foreign-request",
            "/origin",
        )
    ]
    checks += [
        ("POST", f"/api/sessions/{sid}{suffix}", None)
        for suffix in ("/start", "/resume", "/pause", "/finish")
    ]
    checks += [
        (
            "POST",
            f"/api/sessions/{sid}/answers",
            {"answer": "forged", "idempotency_key": "foreign-key"},
        ),
        (
            "POST",
            f"/api/sessions/{sid}/operations",
            {"kind": "start", "idempotency_key": "foreign-key"},
        ),
        ("POST", f"/api/sessions/{sid}/operations/foreign-operation/retry", None),
        ("DELETE", f"/api/sessions/{sid}/transcriptions/foreign-request", None),
        ("GET", f"/api/resumes/{rid}/structure", None),
        ("GET", f"/api/resumes/{rid}/projects", None),
        ("POST", f"/api/resumes/{rid}/confirm", {"corrected_redacted_text": "forged"}),
        ("POST", f"/api/resumes/{rid}/projects/extract", None),
    ]
    for method, path, body in checks:
        response = client.request(method, path, headers=other, json=body)
        assert response.status_code == 404, (method, path, response.text)
        assert "PRIVATE-OWNER-ONLY" not in response.text
    assert (
        client.post(
            f"/api/sessions/{sid}/transcriptions",
            headers={**other, "Content-Type": "audio/wav"},
            content=b"not-consumed",
        ).status_code
        == 404
    )
    assert client.get("/api/privacy/export", headers=other).json()["sessions"] == []
    assert client.get(f"/api/sessions/{sid}", headers=owner).json() == session


def test_service_boundaries_reject_foreign_user_without_route_checks():
    with SessionLocal() as db:
        owner, other = [
            User(email=f"{name}@synthetic.invalid", password_hash="synthetic")
            for name in ("owner", "other")
        ]
        db.add_all([owner, other])
        db.flush()
        session = AssessmentSession(
            user_id=owner.id, role_id="backend-engineer", role_version="v2.0"
        )
        db.add(session)
        db.flush()
        turn = InterviewTurn(
            session_id=session.id,
            sequence=1,
            question_id="synthetic",
            question_version="v1",
            primary_competency_id="backend.api-design",
            encrypted_question=encrypt_text("Private question"),
        )
        db.add(turn)
        db.commit()
        calls = [
            lambda: interviews._owned_session(db, other, session.id),
            lambda: operations.owned_operation(db, other, session.id, "missing"),
            lambda: reports.ensure_report(db, other, session),
            lambda: revision.owned_turn(db, other, turn.id),
            lambda: owned_session(db, other, session.id),
            lambda: study_export(db, other, session.id),
            lambda: voice.owned(db, other.id, session.id),
        ]
        for call in calls:
            with pytest.raises(HTTPException) as rejected:
                call()
            assert rejected.value.status_code == 404
        foreign_session = AssessmentSession(
            user_id=other.id, role_id="backend-engineer", role_version="v2.0"
        )
        db.add(foreign_session)
        db.flush()
        with pytest.raises(ValueError, match="belong"):
            candidate_context.register_topics(db, foreign_session, turn, "forged", None)


def test_deleted_identity_and_wrong_password_cannot_access_other_export_or_delete(client):
    owner = auth_header(client, "stage8b-survivor@example.com")
    other = auth_header(client, "stage8b-delete@example.com")
    response = client.request(
        "DELETE", "/api/privacy/account", headers=other, json={"password": "incorrect-password-123"}
    )
    assert response.status_code == 401
    assert (
        client.request(
            "DELETE",
            "/api/privacy/account",
            headers=other,
            json={"password": "secure-password-123"},
        ).status_code
        == 204
    )
    assert client.get("/api/privacy/export", headers=other).status_code == 401
    assert client.get("/api/auth/me", headers=owner).status_code == 200


def test_bound_ciphertext_cannot_be_adopted_by_another_owner_or_field():
    encrypted = encrypt_bound("synthetic sensitive text", "owner-A:field")
    assert "synthetic sensitive text" not in encrypted
    assert decrypt_bound(encrypted, "owner-A:field") == "synthetic sensitive text"
    with pytest.raises(ValueError, match="context mismatch"):
        decrypt_bound(encrypted, "owner-B:field")


def test_expired_or_tampered_session_token_is_rejected(monkeypatch):
    from app.config import get_settings

    monkeypatch.setattr("itsdangerous.timed.time.time", lambda: 1_800_000_000)
    token = create_access_token("synthetic-user")
    assert read_access_token(token) == "synthetic-user"
    assert read_access_token(token + "tampered") is None
    monkeypatch.setattr(
        "itsdangerous.timed.time.time",
        lambda: 1_800_000_001 + get_settings().access_token_minutes * 60,
    )
    assert read_access_token(token) is None


def test_production_headers_hosts_docs_and_auth_limiter(client, monkeypatch):
    from types import SimpleNamespace

    from app.api import security_boundary

    monkeypatch.setattr(
        security_boundary,
        "get_settings",
        lambda: SimpleNamespace(environment="production", allowed_hosts=["testserver"]),
    )
    # Replace only the process-local test limiter, preserving any surrounding test state.
    monkeypatch.setattr(security_boundary, "_attempts", {})
    response = client.get("/health", headers={"Origin": "https://untrusted.example"})
    assert response.headers["Cache-Control"] == "no-store"
    assert response.headers["X-Content-Type-Options"] == "nosniff"
    assert "access-control-allow-origin" not in response.headers
    assert client.get("/health", headers={"Host": "untrusted.example"}).status_code == 400
    assert client.get("/openapi.json").status_code == 404
    for _ in range(30):
        assert client.post("/api/auth/login", json={}).status_code == 422
    assert client.post("/api/auth/login", json={}).status_code == 429
    # Forwarded headers cannot bypass the backend peer limiter.
    assert (
        client.post(
            "/api/auth/login", headers={"X-Forwarded-For": "192.0.2.9"}, json={}
        ).status_code
        == 429
    )
    assert client.get("/api/auth/me").status_code == 401
