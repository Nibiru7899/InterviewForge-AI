import json
from concurrent.futures import ThreadPoolExecutor
from threading import Barrier

import pytest
from alembic import command
from alembic.autogenerate import compare_metadata
from alembic.config import Config
from alembic.migration import MigrationContext
from app.application.consent import hosted_allowed, read_consent, save_consent
from app.config import get_settings
from app.infrastructure.crypto import decrypt_bound, encrypt_text
from app.infrastructure.database import Base, SessionLocal
from app.infrastructure.models import (
    AssessmentSession,
    Consent,
    InterviewTurn,
    Resume,
    ResumeVersion,
    User,
)
from fastapi import HTTPException
from sqlalchemy import create_engine, event, func, inspect, select, text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session


def migration_database(tmp_path, monkeypatch, revision="head"):
    url = f"sqlite:///{tmp_path / 'migrations.db'}"
    monkeypatch.setenv("INTERVIEWFORGE_DATABASE_URL", url)
    get_settings.cache_clear()
    command.upgrade(Config("alembic.ini"), revision)
    return create_engine(url)


def test_migration_schema_matches_models(tmp_path, monkeypatch):
    engine = migration_database(tmp_path, monkeypatch)
    with engine.connect() as connection:
        differences = compare_metadata(MigrationContext.configure(connection), Base.metadata)
    engine.dispose()
    assert differences == []


def seed_context(engine):
    with engine.begin() as connection:
        connection.execute(
            User.__table__.insert().values(
                id="u", email="synthetic@example.com", password_hash="synthetic"
            )
        )
        connection.execute(
            Resume.__table__.insert().values(
                id="r",
                user_id="u",
                original_filename="synthetic.pdf",
                mime_type="application/pdf",
                encrypted_redacted_text=encrypt_text("synthetic"),
            )
        )
        connection.execute(
            ResumeVersion.__table__.insert().values(
                id="v",
                resume_id="r",
                encrypted_redacted_text=encrypt_text("synthetic"),
                source_hash="0" * 64,
            )
        )
        connection.execute(
            AssessmentSession.__table__.insert().values(
                id="s",
                user_id="u",
                resume_version_id="v",
                role_id="backend-engineer",
                role_version="v2",
            )
        )
        connection.execute(
            InterviewTurn.__table__.insert().values(
                id="t",
                session_id="s",
                sequence=1,
                question_id="historical",
                question_version="v2",
                primary_competency_id="api",
                encrypted_question=encrypt_text("Synthetic question?"),
                follow_up_signals={"detected_gaps": ["SYNTHETIC_PRIVATE_DIAGNOSTIC"]},
            )
        )


def test_historical_encryption_preserves_reports_and_scores(tmp_path, monkeypatch):
    engine = migration_database(tmp_path, monkeypatch, "0011_evidence_contradictions")
    seed_context(engine)
    with engine.begin() as connection:
        connection.execute(
            text(
                "INSERT INTO assessment_reports (id,session_id,facts,encrypted_facts,"
                "encrypted_narrative,narrative_source,created_at) VALUES "
                "('report','s','{}','immutable-ciphertext','saved-narrative','fallback','2026-10-13')"
            )
        )
        before = connection.execute(text("SELECT * FROM assessment_reports")).one()
    command.upgrade(Config("alembic.ini"), "head")
    with engine.connect() as connection:
        row = connection.execute(
            text("SELECT follow_up_signals,encrypted_follow_up_signals FROM interview_turns")
        ).one()
        assert json.loads(row.follow_up_signals) == {}
        assert "SYNTHETIC_PRIVATE_DIAGNOSTIC" not in row.encrypted_follow_up_signals
        assert json.loads(decrypt_bound(row.encrypted_follow_up_signals, "turn:t:s:signals")) == {
            "detected_gaps": ["SYNTHETIC_PRIVATE_DIAGNOSTIC"]
        }
        assert connection.execute(text("SELECT * FROM assessment_reports")).one() == before
        assert (
            connection.execute(text("SELECT status FROM assessment_sessions")).scalar_one()
            == "ready"
        )
    command.upgrade(Config("alembic.ini"), "head")
    with engine.connect() as connection:
        assert (
            connection.execute(
                text("SELECT encrypted_follow_up_signals FROM interview_turns")
            ).scalar_one()
            == row.encrypted_follow_up_signals
        )
    engine.dispose()


@pytest.mark.parametrize("invalid", ["duplicate_consent", "null", "orphan", "signals"])
def test_invalid_historical_data_blocks_before_changes(tmp_path, monkeypatch, invalid):
    engine = migration_database(tmp_path, monkeypatch, "0011_evidence_contradictions")
    seed_context(engine)
    with engine.begin() as connection:
        if invalid == "duplicate_consent":
            for id in ("c1", "c2"):
                connection.execute(
                    text("INSERT INTO consents VALUES (:id,'u',0,0,'2026-10-13')"), {"id": id}
                )
        elif invalid == "null":
            connection.execute(text("UPDATE assessment_sessions SET active_seconds=NULL"))
        elif invalid == "orphan":
            connection.execute(text("UPDATE assessment_sessions SET selected_project_id='missing'"))
        else:
            connection.execute(text("UPDATE interview_turns SET follow_up_signals='[]'"))
        before = connection.execute(
            text("SELECT follow_up_signals FROM interview_turns")
        ).scalar_one()
    with pytest.raises(RuntimeError):
        command.upgrade(Config("alembic.ini"), "head")
    with engine.connect() as connection:
        assert (
            connection.execute(text("SELECT version_num FROM alembic_version")).scalar_one()
            == "0011_evidence_contradictions"
        )
        assert "revision" not in {c["name"] for c in inspect(connection).get_columns("consents")}
        assert "encrypted_follow_up_signals" not in {
            c["name"] for c in inspect(connection).get_columns("interview_turns")
        }
        assert (
            connection.execute(text("SELECT follow_up_signals FROM interview_turns")).scalar_one()
            == before
        )
    engine.dispose()


def test_migration_constraints_and_atomic_consent(tmp_path, monkeypatch):
    engine = migration_database(tmp_path, monkeypatch)
    seed_context(engine)
    barrier = Barrier(8)

    def create():
        with Session(engine) as db:
            barrier.wait(timeout=5)
            return save_consent(db, "u").hosted_processing

    with ThreadPoolExecutor(max_workers=8) as pool:
        assert list(pool.map(lambda _: create(), range(8))) == [False] * 8
    with Session(engine) as db:
        assert db.scalar(select(func.count()).select_from(Consent)) == 1
        first = save_consent(db, "u", True, False, 1)
        revision = first.revision
        assert save_consent(db, "u", False, False, revision).revision == revision + 1
        with pytest.raises(HTTPException) as failure:
            save_consent(db, "u", True, False, revision)
        assert failure.value.status_code == 409
        assert not hosted_allowed(db, "u")
    with engine.connect() as connection:
        connection.exec_driver_sql("PRAGMA foreign_keys=ON")
        connection.commit()
        for statement in (
            "UPDATE assessment_sessions SET selected_project_id='missing'",
            "UPDATE assessment_sessions SET active_seconds=NULL",
            "UPDATE interview_turns SET session_id='missing'",
            "INSERT INTO consents (id,user_id,hosted_processing,long_term_memory,updated_at) "
            "VALUES ('duplicate','u',0,0,'2026-10-13')",
            "INSERT INTO users (id,email,password_hash,created_at) "
            "VALUES ('duplicate','synthetic@example.com','synthetic','2026-10-13')",
        ):
            with pytest.raises(IntegrityError):
                connection.execute(text(statement))
            connection.rollback()
    engine.dispose()


def test_concurrent_revision_updates_only_one_wins(tmp_path, monkeypatch):
    engine = migration_database(tmp_path, monkeypatch)
    seed_context(engine)
    with Session(engine) as db:
        save_consent(db, "u")
    barrier = Barrier(2)

    def update(hosted):
        with Session(engine) as db:
            barrier.wait(timeout=5)
            try:
                save_consent(db, "u", hosted, False, 1)
                return 200
            except HTTPException as failure:
                return failure.status_code

    with ThreadPoolExecutor(max_workers=2) as pool:
        assert sorted(pool.map(update, [True, False])) == [200, 409]
    engine.dispose()


def test_signal_encryption_context_and_legacy_read(tmp_path, monkeypatch):
    engine = migration_database(tmp_path, monkeypatch)
    seed_context(engine)
    with Session(engine) as db:
        turn = db.get(InterviewTurn, "t")
        assert turn.follow_up_signals["detected_gaps"] == ["SYNTHETIC_PRIVATE_DIAGNOSTIC"]
        turn.follow_up_signals = {"diagnostic": "SYNTHETIC_PRIVATE_NEW"}
        db.commit()
        assert turn.follow_up_signals == {"diagnostic": "SYNTHETIC_PRIVATE_NEW"}
        cipher = turn.encrypted_follow_up_signals
        for context in ("turn:other:s:signals", "turn:t:other:signals"):
            with pytest.raises(ValueError):
                decrypt_bound(cipher, context)
        assert (
            db.execute(text("SELECT follow_up_signals FROM interview_turns")).scalar_one() == "{}"
        )
        assert "SYNTHETIC_PRIVATE_NEW" not in cipher
    engine.dispose()


def test_consent_identity_cache_cannot_ignore_revocation(tmp_path, monkeypatch):
    engine = migration_database(tmp_path, monkeypatch)
    seed_context(engine)
    with Session(engine, expire_on_commit=False) as stale, Session(engine) as other:
        save_consent(stale, "u", True)
        cached = read_consent(stale, "u")
        stale.commit()
        save_consent(other, "u", False)
        assert cached.hosted_processing is True
        assert not hosted_allowed(stale, "u")
    engine.dispose()


@pytest.fixture
def migrated_client(tmp_path, monkeypatch):
    from app.main import app
    from fastapi.testclient import TestClient

    previous = SessionLocal.kw["bind"]
    engine = migration_database(tmp_path, monkeypatch)

    @event.listens_for(engine, "connect")
    def foreign_keys(connection, _):
        connection.execute("PRAGMA foreign_keys=ON")

    SessionLocal.configure(bind=engine)
    try:
        with TestClient(app) as client:
            yield client
    finally:
        SessionLocal.configure(bind=previous)
        engine.dispose()


def test_failed_commit_does_not_save_consent(tmp_path, monkeypatch):
    engine = migration_database(tmp_path, monkeypatch)
    seed_context(engine)
    with Session(engine) as db:
        save_consent(db, "u")
    with Session(engine) as db:

        def fail():
            raise RuntimeError("Synthetic commit failure")

        monkeypatch.setattr(db, "commit", fail)
        with pytest.raises(RuntimeError, match="Synthetic commit failure"):
            save_consent(db, "u", True, True, 1)
    with Session(engine) as db:
        stored = read_consent(db, "u")
        assert stored.revision == 1
        assert stored.hosted_processing is False and stored.long_term_memory is False
    engine.dispose()


def test_idempotency_index_preserved_on_migration_built_database(tmp_path, monkeypatch):
    engine = migration_database(tmp_path, monkeypatch)
    seed_context(engine)
    with engine.begin() as connection:
        connection.execute(text("UPDATE interview_turns SET idempotency_key='synthetic-key'"))
    with engine.connect() as connection:
        row = dict(connection.execute(text("SELECT * FROM interview_turns")).mappings().one())
        row.update(id="new-turn", sequence=2)
        from sqlalchemy import MetaData, Table

        table = Table("interview_turns", MetaData(), autoload_with=connection)
        # Decode reflected JSON; an exact idempotency duplicate must fail even at another sequence.
        for column in (
            "generation_validation",
            "follow_up_signals",
            "assessment_objective",
            "rubric_snapshot",
        ):
            row[column] = json.loads(row[column])
        from datetime import datetime

        row["asked_at"] = datetime.fromisoformat(row["asked_at"])
        with pytest.raises(IntegrityError):
            connection.execute(table.insert().values(**row))
        connection.rollback()
    engine.dispose()


def test_postgresql_upsert_uses_unique_candidate_key():
    from sqlalchemy.dialects import postgresql
    from sqlalchemy.dialects.postgresql import insert

    statement = (
        insert(Consent)
        .values(user_id="synthetic")
        .on_conflict_do_nothing(index_elements=[Consent.user_id])
    )
    sql = str(statement.compile(dialect=postgresql.dialect()))
    assert "ON CONFLICT (user_id) DO NOTHING" in sql


def test_migration_failure_rolls_back_encryption_and_schema(tmp_path, monkeypatch):

    engine = migration_database(tmp_path, monkeypatch, "0011_evidence_contradictions")
    seed_context(engine)

    # Alembic loads its modules independently: inject failure at SQL execution instead.
    from sqlalchemy.engine import Engine

    def fail(connection, cursor, statement, parameters, context, many):
        if "CREATE TABLE _alembic_tmp_consents" in statement:
            raise RuntimeError("Synthetic migration interruption")

    event.listen(Engine, "before_cursor_execute", fail)
    try:
        with pytest.raises(RuntimeError, match="Synthetic migration interruption"):
            command.upgrade(Config("alembic.ini"), "head")
    finally:
        event.remove(Engine, "before_cursor_execute", fail)
    with engine.connect() as connection:
        assert "encrypted_follow_up_signals" not in {
            c["name"] for c in inspect(connection).get_columns("interview_turns")
        }
        assert (
            "SYNTHETIC_PRIVATE_DIAGNOSTIC"
            in connection.execute(
                text("SELECT follow_up_signals FROM interview_turns")
            ).scalar_one()
        )
        assert (
            connection.execute(text("SELECT version_num FROM alembic_version")).scalar_one()
            == "0011_evidence_contradictions"
        )
    engine.dispose()


def test_migrated_api_consent_ownership_and_failure(migrated_client, monkeypatch):
    from conftest import auth_header

    client = migrated_client
    owner = auth_header(client)
    other = auth_header(client, "other@example.com")
    initial = client.get("/api/consent", headers=owner).json()
    assert initial["hosted_processing"] is False and initial["revision"] == 1
    saved = client.put(
        "/api/consent", headers=owner, json={"hosted_processing": True, "expected_revision": 1}
    )
    assert saved.status_code == 200
    assert client.get("/api/consent", headers=other).json()["hosted_processing"] is False
    stale = client.put("/api/consent", headers=owner, json={"expected_revision": 1})
    assert stale.status_code == 409
    assert client.get("/api/consent", headers=owner).json() == saved.json()
    # Old clients remain compatible (atomic last-write-wins).
    assert client.put("/api/consent", headers=owner, json={}).status_code == 200
    assert client.get("/api/consent").status_code == 401


def test_queued_revocation_encryption_export_and_deletion(migrated_client, monkeypatch):
    from app.application import operations
    from conftest import auth_header
    from test_phase2_operations import setup

    client = migrated_client
    headers, sid, fake, _, _ = setup(client, monkeypatch)
    monkeypatch.setattr("app.api.routes.dispatch", lambda _: None)
    operation = client.post(
        f"/api/sessions/{sid}/operations",
        headers=headers,
        json={"kind": "start", "idempotency_key": "queued-start"},
    )
    assert operation.status_code == 202
    client.put("/api/consent", headers=headers, json={"hosted_processing": False})
    fake.calls.clear()
    operations.run_operation(operation.json()["id"])
    assert not fake.calls
    live = client.get(f"/api/sessions/{sid}/live", headers=headers).json()
    assert live["turn"]
    answer = client.post(
        f"/api/sessions/{sid}/answers",
        headers=headers,
        json={
            "answer": "Synthetic answer, evaluation consent is disabled.",
            "idempotency_key": "synthetic-answer",
        },
    )
    assert answer.status_code == 200
    with SessionLocal() as db:
        turn = db.get(InterviewTurn, live["turn"]["id"])
        turn.follow_up_signals = {"diagnostic": "SYNTHETIC_PRIVATE_EXPORT"}
        db.commit()
        assert (
            db.execute(
                text("SELECT follow_up_signals FROM interview_turns WHERE id=:id"), {"id": turn.id}
            ).scalar_one()
            == "{}"
        )
    other = auth_header(client, "isolated@example.com")
    assert client.get(f"/api/sessions/{sid}/live", headers=other).status_code == 404
    assert "SYNTHETIC_PRIVATE_EXPORT" not in client.get("/api/privacy/export", headers=other).text
    exported = client.get("/api/privacy/export", headers=headers)
    assert exported.status_code == 200 and "SYNTHETIC_PRIVATE_EXPORT" in exported.text
    deleted = client.request(
        "DELETE", "/api/privacy/account", headers=headers, json={"password": "secure-password-123"}
    )
    assert deleted.status_code == 204, deleted.text
    with SessionLocal() as db:
        assert db.get(InterviewTurn, live["turn"]["id"]) is None
        assert db.scalar(select(func.count()).select_from(Consent)) == 0
