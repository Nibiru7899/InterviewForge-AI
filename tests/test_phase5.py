import io
import json
import math
import time
from datetime import timedelta

import pytest
from app.assessment.measurement import (
    coverage_gain,
    directional_redundancy,
    measurement_summary,
    normalize_vector,
)
from app.evals.resume_quality import FIXTURES, extract_fixture
from app.infrastructure.crypto import decrypt_bound, encrypt_bound
from app.infrastructure.database import SessionLocal
from app.infrastructure.models import (
    AssessmentReport,
    CompetencyEvidence,
    InterviewOperation,
    InterviewTurn,
    ResumeVersion,
    now,
)
from app.resumes.structured import structure_resume
from pypdf import PdfWriter
from sqlalchemy import text

from tests.conftest import auth_header
from tests.test_objectives_revision import confirmed_resume, role_session


def test_operation_lease_fences_expired_and_replaced_workers(client):
    from app.infrastructure.leases import worker_lease

    headers = auth_header(client)
    sid = role_session(client, headers, confirmed_resume(client, headers))
    with SessionLocal() as db:
        operation = InterviewOperation(
            session_id=sid,
            kind="start",
            idempotency_key="lease-test",
            request_hash="test",
            status="running",
            lease_owner="worker-a",
            lease_expires_at=now() + timedelta(seconds=30),
        )
        db.add(operation)
        db.commit()
        oid = operation.id
    token = worker_lease.set((oid, "worker-b"))
    try:
        with SessionLocal() as db, pytest.raises(RuntimeError, match="lease"):
            db.commit()
    finally:
        worker_lease.reset(token)
    with SessionLocal() as db:
        operation = db.get(InterviewOperation, oid)
        operation.lease_expires_at = now() - timedelta(seconds=1)
        db.commit()
    token = worker_lease.set((oid, "worker-a"))
    try:
        with SessionLocal() as db, pytest.raises(RuntimeError, match="lease"):
            db.commit()
    finally:
        worker_lease.reset(token)


def test_recovery_preserves_other_workers_and_releases_expired_lease(client):
    from app.application.operations import recover_expired_session, recover_interrupted_operations

    headers = auth_header(client)
    sid = role_session(client, headers, confirmed_resume(client, headers))
    with SessionLocal() as db:
        operation = InterviewOperation(
            session_id=sid,
            kind="start",
            idempotency_key="recovery-test",
            request_hash="test",
            status="running",
            active_slot=1,
            lease_owner="worker-a",
            lease_expires_at=now() + timedelta(seconds=30),
        )
        db.add(operation)
        db.commit()
        oid = operation.id
    recover_interrupted_operations()
    with SessionLocal() as db:
        assert db.get(InterviewOperation, oid).status == "running"
        db.get(InterviewOperation, oid).lease_expires_at = now() - timedelta(seconds=1)
        db.commit()
        recover_expired_session(db, sid)
        assert db.get(InterviewOperation, oid).status == "failed"
        assert db.get(InterviewOperation, oid).active_slot is None


@pytest.mark.parametrize(
    "fixture", json.loads(FIXTURES.read_text()), ids=lambda value: value["name"]
)
def test_native_resume_provenance_and_separation(fixture):
    document = extract_fixture(fixture)
    structured = structure_resume(document.text, "fixture", document.blocks, document.parser)
    assert all(document.text[b.start_offset : b.end_offset] == b.text for b in structured.blocks)
    assert all(item.source_span_ids for item in structured.items)
    actual = {
        item.displayed_name
        for item in structured.items
        if item.category == "SKILLS" and item.explicitly_listed
    }
    assert actual == set(fixture["explicit"])
    assert {
        item.displayed_name
        for item in structured.items
        if item.category == "SKILLS" and item.project_derived
    } == set(fixture["project_technologies"])
    assert all(not item.confirmed for item in structured.items)
    if fixture["format"] == "table":
        assert all(block.kind == "table" for block in document.blocks)
    if fixture["format"] == "pdf":
        assert all(block.page == 1 for block in document.blocks)


def test_unmapped_literal_skills_are_preserved_without_invented_canonical_ids():
    result = structure_resume(
        "Skills\nSpring Boot, Kotlin, Python\nProjects\nAtlas\nTools: CustomQueue", "v"
    )
    skills = {item.displayed_name: item for item in result.items if item.category == "SKILLS"}
    assert skills["Spring Boot"].canonical_id is None and skills["Spring Boot"].explicitly_listed
    assert skills["Kotlin"].canonical_id is None
    assert skills["CustomQueue"].project_derived and not skills["CustomQueue"].explicitly_listed
    assert skills["Python"].canonical_id == "python"
    assert all(item.source_span_ids and not item.confirmed for item in skills.values())


@pytest.mark.parametrize(
    "name,content,mime,code",
    [
        ("empty.pdf", b"", "application/pdf", 422),
        ("wrong.docx", b"%PDF-malformed", "application/pdf", 415),
        ("bad.pdf", b"%PDF-malformed", "application/pdf", 422),
        (
            "bad.docx",
            b"PKmalformed",
            "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
            422,
        ),
        ("huge.pdf", b"%PDF" + b"x" * (8 * 1024 * 1024), "application/pdf", 413),
    ],
    ids=["empty", "extension", "malformed-pdf", "malformed-docx", "oversize"],
)
def test_upload_validation(client, name, content, mime, code):
    response = client.post(
        "/api/resumes", headers=auth_header(client), files={"file": (name, content, mime)}
    )
    assert response.status_code == code


def test_scanned_and_encrypted_pdf_safe_errors(client):
    headers = auth_header(client)
    writer = PdfWriter()
    writer.add_blank_page(width=612, height=792)
    output = io.BytesIO()
    writer.write(output)
    response = client.post(
        "/api/resumes",
        headers=headers,
        files={"file": ("scan.pdf", output.getvalue(), "application/pdf")},
    )
    assert response.status_code == 422 and "OCR_REQUIRED" in response.json()["detail"]
    writer.encrypt("synthetic-password")
    output = io.BytesIO()
    writer.write(output)
    response = client.post(
        "/api/resumes",
        headers=headers,
        files={"file": ("locked.pdf", output.getvalue(), "application/pdf")},
    )
    assert response.status_code == 422 and "PASSWORD_PROTECTED" in response.json()["detail"]


@pytest.mark.parametrize(
    "text_value",
    [
        "x" * 4001,
        "\n".join("x" * 101 for _ in range(991)),
        "Skills\n" + "\n".join(f"Tool{index}, Framework{index}" for index in range(751)),
    ],
    ids=["long-line", "total-text-size", "too-many-items"],
)
def test_complex_extracted_text_fails_safely_not_as_server_error(client, text_value):
    headers = auth_header(client)
    rid = confirmed_resume(client, headers)
    result = client.post(
        f"/api/resumes/{rid}/confirm",
        headers=headers,
        json={"corrected_redacted_text": text_value},
    )
    assert result.status_code == 422
    detail = result.json()["detail"]
    if len(text_value) > 100_000:
        # The API schema rejects this before extraction, with its own safe 422 contract.
        assert detail[0]["type"] == "string_too_long"
        assert detail[0]["loc"] == ["body", "corrected_redacted_text"]
    else:
        assert "DOCUMENT_TOO_COMPLEX" in detail


def test_repeated_skill_provenance_remains_loadable_within_document_limit():
    from app.resumes.structured import CandidateResume

    result = structure_resume("Skills\n" + "\n".join("Python" for _ in range(200)), "fixture")
    restored = CandidateResume.model_validate_json(result.model_dump_json())
    assert len(restored.items[0].source_span_ids) == 200


def test_structured_review_ownership_provenance_and_revision(client):
    headers = auth_header(client)
    rid = confirmed_resume(client, headers)
    url = f"/api/resumes/{rid}/structure"
    original = client.get(url, headers=headers).json()
    other = auth_header(client, "other-review@example.com")
    assert client.get(url, headers=other).status_code == 404
    edited = json.loads(json.dumps(original))
    edited["items"][0]["raw_text"] = "Fabricated source"
    assert client.patch(url, headers=headers, json=edited).status_code == 422
    edited = json.loads(json.dumps(original))
    edited["items"][0]["displayed_name"] = "Candidate corrected claim"
    edited["items"][0]["confirmed"] = True
    response = client.patch(url, headers=headers, json=edited)
    assert response.status_code == 200
    assert response.json()["items"][0]["source_type"] == "USER_CONFIRMED_ADDITION"
    assert client.patch(url, headers=headers, json=edited).status_code == 409
    assert client.get(url, headers=headers).json() == response.json()
    with SessionLocal() as db:
        version = db.get(ResumeVersion, original["source_version"])
        assert "Candidate corrected" not in version.encrypted_structure
    assert (
        client.get("/api/privacy/export", headers=headers).json()["resume_versions"][0][
            "structured_resume"
        ]["revision"]
        == 1
    )


def test_concurrent_resume_reviews_do_not_overwrite_each_other(client, monkeypatch):
    from concurrent.futures import ThreadPoolExecutor
    from threading import Barrier

    from app.api import routes

    headers = auth_header(client)
    rid = confirmed_resume(client, headers)
    url = f"/api/resumes/{rid}/structure"
    original = client.get(url, headers=headers).json()
    reader = routes.get_resume_structure
    barrier = Barrier(2)

    def synchronized(*args):
        data = reader(*args)
        barrier.wait(timeout=5)
        return data

    monkeypatch.setattr(routes, "get_resume_structure", synchronized)
    with ThreadPoolExecutor(max_workers=2) as executor:
        futures = [
            executor.submit(client.patch, url, headers=headers, json=original) for _ in range(2)
        ]
        assert sorted(future.result(timeout=10).status_code for future in futures) == [200, 409]


def test_measurement_coverage_uses_only_independent_criterion_evidence():
    turn = InterviewTurn(
        id="q1",
        session_id="s",
        primary_competency_id="a",
        difficulty=0.5,
        assessment_objective={"measurement_vector": {"a": 1, "b": 0.5}},
    )
    aggregate = CompetencyEvidence(
        turn_id="q1",
        competency_id="a",
        criterion_id="aggregate",
        novelty_family="family",
        reliability=0.8,
        score=0.9,
        start_offset=0,
        end_offset=5,
    )
    criterion = CompetencyEvidence(
        turn_id="q1",
        competency_id="a",
        criterion_id="rubric",
        novelty_family="family",
        reliability=0.8,
        score=0.9,
        start_offset=0,
        end_offset=5,
    )
    empty = measurement_summary(["a", "b"], [turn], [aggregate])
    assert empty["coverage"] == {"a": 0, "b": 0}
    summary = measurement_summary(["a", "b"], [turn], [aggregate, criterion])
    expected = 1 - math.exp(-normalize_vector({"a": 1, "b": 0.5})["a"] * 0.8 * 0.75)
    assert summary["coverage"]["a"] == pytest.approx(expected)
    assert summary["coverage"]["b"] == 0
    assert summary["measurement_matrix"][0][1] == 0
    repeated = CompetencyEvidence(
        turn_id="q1",
        competency_id="a",
        criterion_id="aggregate",
        novelty_family="family",
        reliability=0.8,
        score=0.9,
    )
    assert (
        measurement_summary(["a", "b"], [turn], [aggregate, criterion, repeated])["coverage"]
        == summary["coverage"]
    )


def test_vectors_similarity_and_unobserved_need():
    assert normalize_vector({}) == {}
    assert directional_redundancy({"a": 1}, [{"a": 1}]) == 1
    assert directional_redundancy({"b": 1}, [{"a": 1}]) == 0
    assert coverage_gain({"a": 1}, {"a": 1}, {"a": 1}, {"a": 0}) == 1
    with pytest.raises(ValueError):
        normalize_vector({"a": float("nan")})
    zero = measurement_summary(["a"], [], [])
    assert zero["unobserved_directions"] == ["a"]
    assert zero["effective_rank"] in {None, 0}


@pytest.mark.parametrize("status", [429, 503])
def test_provider_suppression_has_bounded_retries_and_no_new_requests(
    monkeypatch, status, metered_adapter
):
    import httpx
    from app.agents.contracts import InterviewerOutput
    from app.agents.deepseek import AgentRole
    from app.config import get_settings

    monkeypatch.setenv("INTERVIEWFORGE_DEEPSEEK_API_KEY", "synthetic-test-key")
    get_settings.cache_clear()
    requests = []

    def response(request):
        requests.append(request)
        return httpx.Response(status, json={"error": {"message": "synthetic provider failure"}})

    adapter = metered_adapter(httpx.MockTransport(response))
    try:
        first = adapter.invoke(AgentRole.INTERVIEWER, "test", "test", InterviewerOutput, False)
        second = adapter.invoke(AgentRole.INTERVIEWER, "test", "test", InterviewerOutput, False)
        assert first.http_status == status and first.request_count == 1
        assert (
            second.request_count == 0 and second.failure_code == "provider_temporarily_suppressed"
        )
        assert len(requests) == 1
    finally:
        adapter.close()


def test_model_policy_production_secrets_and_provider_url():
    from app.config import Settings
    from cryptography.fernet import Fernet
    from pydantic import ValidationError

    with pytest.raises(ValidationError):
        Settings(_env_file=None, environment="production")
    with pytest.raises(ValidationError) as invalid:
        Settings(
            _env_file=None, environment="production", deepseek_api_key="synthetic-sensitive-key"
        )
    assert "synthetic-sensitive-key" not in str(invalid.value)
    with pytest.raises(ValidationError):
        Settings(_env_file=None, model_evaluator="example/paid", allow_paid_models=True)
    with pytest.raises(ValidationError):
        Settings(_env_file=None, deepseek_base_url="http://unsafe-provider.example/api")
    settings = Settings(
        _env_file=None,
        environment="production",
        allow_paid_models=True,
        fernet_key=Fernet.generate_key().decode(),
        session_secret="x" * 32,
        model_evaluator="deepseek-v4-pro",
        database_url="postgresql+psycopg://interviewforge:synthetic-safe-password@db/interviewforge",
        allowed_hosts=["localhost"],
    )
    assert settings.model_evaluator == "deepseek-v4-pro"  # No inference is performed.


def test_fresh_and_historical_report_migration_roundtrip(tmp_path, monkeypatch):
    from alembic import command
    from alembic.config import Config
    from app.config import get_settings
    from sqlalchemy import create_engine, inspect

    path = tmp_path / "historical-report.db"
    monkeypatch.setenv("INTERVIEWFORGE_DATABASE_URL", f"sqlite:///{path}")
    get_settings.cache_clear()
    config = Config("alembic.ini")
    command.upgrade(config, "0009_phase3_targeting")
    migration_engine = create_engine(f"sqlite:///{path}")
    facts = {
        "display_title": "Synthetic historical report",
        "competencies": [],
        "schema": "saved-v1",
    }
    with migration_engine.begin() as connection:
        # SQLite foreign keys are not enabled on this isolated fixture connection.
        connection.execute(
            text(
                "INSERT INTO assessment_reports "
                "(id,session_id,facts,encrypted_narrative,narrative_source,created_at) "
                "VALUES ('old-report','old-session',:facts,:narrative,'fallback','2026-10-05')"
            ),
            {"facts": json.dumps(facts), "narrative": "encrypted-fixture"},
        )
    command.upgrade(config, "0011_evidence_contradictions")
    with migration_engine.connect() as connection:
        row = connection.execute(
            text("SELECT facts, encrypted_facts FROM assessment_reports")
        ).one()
        assert json.loads(row.facts) == {}
        assert (
            json.loads(decrypt_bound(row.encrypted_facts, "report:old-report:old-session:facts"))
            == facts
        )
        assert "encrypted_structure" in {
            column["name"] for column in inspect(connection).get_columns("resume_versions")
        }
    command.downgrade(config, "0009_phase3_targeting")
    with migration_engine.connect() as connection:
        assert (
            json.loads(
                connection.execute(text("SELECT facts FROM assessment_reports")).scalar_one()
            )
            == facts
        )
    command.upgrade(config, "0011_evidence_contradictions")
    migration_engine.dispose()


def test_report_facts_encrypted_and_context_bound(client):
    headers = auth_header(client)
    sid = role_session(client, headers, confirmed_resume(client, headers))
    client.post(f"/api/sessions/{sid}/start", headers=headers)
    client.post(f"/api/sessions/{sid}/finish", headers=headers)
    report = client.get(f"/api/sessions/{sid}/report", headers=headers).json()
    assert "assessment_measurement" in report
    with SessionLocal() as db:
        row = db.execute(text("SELECT facts, encrypted_facts FROM assessment_reports")).one()
        assert json.loads(row.facts) == {}
        assert "competencies" not in row.encrypted_facts
        stored = db.query(AssessmentReport).one()
        assert stored.facts["session_id"] == sid
        with pytest.raises(ValueError):
            decrypt_bound(stored.encrypted_facts, "wrong-row")
    assert decrypt_bound(encrypt_bound("synthetic", "owner:field"), "owner:field") == "synthetic"


def test_asr_excludes_processing_time_and_blocks_concurrent_answer(client, monkeypatch):
    from app.api import routes
    from app.application.interviews import _active_elapsed
    from app.infrastructure.models import AssessmentSession

    headers = auth_header(client)
    sid = role_session(client, headers, confirmed_resume(client, headers))
    client.post(f"/api/sessions/{sid}/start", headers=headers)

    client.put("/api/voice/consent", headers=headers, json={"enabled": True, "revision": 0})

    def fake(audio, identity=None):
        with SessionLocal() as db:
            assert db.get(AssessmentSession, sid).active_started_at is None
        response = client.post(
            f"/api/sessions/{sid}/answers",
            headers=headers,
            json={"answer": "A second tab", "idempotency_key": "concurrent-asr-answer"},
        )
        assert response.status_code == 409
        time.sleep(0.05)
        return {
            "text": "editable draft",
            "processing_ms": 50,
            "audio_seconds": 1,
            "real_time_factor": 0.05,
        }

    monkeypatch.setattr(routes, "transcribe", fake)
    assert (
        client.post(
            f"/api/sessions/{sid}/transcriptions",
            headers={**headers, "Content-Type": "audio/webm"},
            content=b"synthetic",
        ).status_code
        == 200
    )
    with SessionLocal() as db:
        session = db.get(AssessmentSession, sid)
        assert session.active_started_at is not None
        assert _active_elapsed(session) < 2
