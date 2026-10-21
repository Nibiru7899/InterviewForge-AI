"""Disposable regression cases for the pre-Stage 8 repairs."""

import asyncio
import json
import time
import tracemalloc
from datetime import timedelta
from pathlib import Path

from app.application import voice
from app.application.interviews import _active_elapsed
from app.infrastructure.database import SessionLocal
from app.infrastructure.models import AssessmentSession, TranscriptionResult, now
from app.main import app
from sqlalchemy import select

from tests.test_stage7_voice import fake, setup_voice


def invoke_upload(sid, headers, chunks, before_receive=None, delay=0.04):
    events = []
    messages = []

    async def run():
        index = 0

        async def receive():
            nonlocal index
            if before_receive:
                before_receive(index)
            await asyncio.sleep(delay)
            if index >= len(chunks):
                return {"type": "http.disconnect"}
            chunk = chunks[index]
            index += 1
            events.append({"chunk": index, "time": time.monotonic(), "bytes": len(chunk)})
            return {"type": "http.request", "body": chunk, "more_body": index < len(chunks)}

        async def send(message):
            messages.append(message)

        await app(
            {
                "type": "http",
                "asgi": {"version": "3.0"},
                "http_version": "1.1",
                "method": "POST",
                "scheme": "http",
                "path": f"/api/sessions/{sid}/transcriptions",
                "raw_path": b"/",
                "query_string": b"",
                "root_path": "",
                "headers": [(k.lower().encode(), v.encode()) for k, v in headers.items()],
                "client": ("127.0.0.1", 1234),
                "server": ("testserver", 80),
            },
            receive,
            send,
        )

    asyncio.run(run())
    return messages, events


def test_slow_upload_admits_before_body_and_excludes_upload(client, monkeypatch):
    h, sid = setup_voice(client)
    monkeypatch.setattr("app.api.routes.transcribe", fake)
    admitted = []
    paused = []
    original = voice._admit

    def admit(*args):
        result = original(*args)
        admitted.append(time.monotonic())
        return result

    def receiving(index):
        with SessionLocal() as db:
            paused.append(db.get(AssessmentSession, sid).active_started_at is None)

    monkeypatch.setattr(voice, "_admit", admit)
    start = time.monotonic()
    tracemalloc.start()
    messages, chunks = invoke_upload(
        sid,
        {**h, "Content-Type": "audio/wav"},
        [b"first", b"second", b"last"],
        receiving,
        delay=0.45,
    )
    _, peak = tracemalloc.get_traced_memory()
    tracemalloc.stop()
    with SessionLocal() as db:
        cache = db.scalar(select(TranscriptionResult))
        session = db.get(AssessmentSession, sid)
        measurement = {
            "upload_start": start,
            "admission": admitted[0],
            "chunks": chunks,
            "finished": time.monotonic(),
            "paused_at_receive": paused,
            "excluded_seconds": cache.excluded_seconds,
            "charged_seconds": _active_elapsed(session),
            "clock_restored": cache.clock_restored,
            "python_peak_bytes": peak,
        }
    Path("docs/verification/pre-stage8/upload-timing.json").write_text(
        json.dumps(measurement, indent=2)
    )
    assert messages[0]["status"] == 200
    assert all(paused), measurement
    assert admitted[0] < chunks[0]["time"]
    assert cache.clock_restored
    assert cache.excluded_seconds >= 1


def test_unauthenticated_upload_rejected_before_body(client):
    consumed = []
    messages, _ = invoke_upload(
        "unknown", {"Content-Type": "audio/wav"}, [b"audio"], lambda index: consumed.append(index)
    )
    assert messages[0]["status"] == 401
    assert not consumed


def test_oversize_stream_restores_clock_without_inference(client, monkeypatch):
    h, sid = setup_voice(client)
    called = []
    monkeypatch.setattr("app.api.routes.transcribe", lambda *args: called.append(True))
    messages, _ = invoke_upload(
        sid, {**h, "Content-Type": "audio/wav"}, [b"a" * (8 * 1024 * 1024), b"x"], delay=0
    )
    assert messages[0]["status"] == 413
    assert not called
    with SessionLocal() as db:
        cache = db.scalar(select(TranscriptionResult))
        assert cache.clock_restored and not cache.encrypted_payload
        assert db.get(AssessmentSession, sid).active_started_at is not None


def test_upload_timeout_restores_clock(client):
    h, sid = setup_voice(client)

    def timeout(index):
        raise TimeoutError

    messages, _ = invoke_upload(sid, {**h, "Content-Type": "audio/wav"}, [b"a"], timeout)
    assert messages[0]["status"] == 408
    with SessionLocal() as db:
        assert db.scalar(select(TranscriptionResult)).clock_restored


def test_connection_loss_restores_clock(client):
    import pytest
    from starlette.requests import ClientDisconnect

    h, sid = setup_voice(client)
    with pytest.raises(ClientDisconnect):
        invoke_upload(sid, {**h, "Content-Type": "audio/wav"}, [], delay=0)
    with SessionLocal() as db:
        assert db.scalar(select(TranscriptionResult)).clock_restored


def test_exhausted_budget_rejected_before_read(client):
    h, sid = setup_voice(client)
    with SessionLocal() as db:
        session = db.get(AssessmentSession, sid)
        session.active_started_at = now() - timedelta(seconds=session.time_budget_seconds + 1)
        db.commit()
    consumed = []
    messages, _ = invoke_upload(
        sid, {**h, "Content-Type": "audio/wav"}, [b"a"], lambda index: consumed.append(index)
    )
    assert messages[0]["status"] == 409
    assert not consumed


def test_runtime_error_classification_and_safe_messages():
    from app.application.asr_worker import failure_code
    from app.application.transcription import failure

    assert failure_code(ValueError("secret model path"), "inference") == "worker_failure"
    assert failure_code(ValueError("unsupported_format"), "decode") == "unsupported_format"
    assert failure_code(ValueError("broken"), "load") == "model_unavailable"
    assert failure_code(OSError("broken"), "decode") == "invalid_audio"
    assert failure("no_speech").status_code == 422
    assert failure("worker_failure").status_code == 503
    assert failure("timeout").status_code == 504
    assert "secret" not in failure("secret path").detail


def test_historical_voice_cleanup_measurement(client):
    from app.infrastructure.models import InterviewOperation
    from sqlalchemy import event, null

    h, sid = setup_voice(client)
    uid = client.get("/api/auth/me", headers=h).json()["id"]
    with SessionLocal() as db:
        for index in range(1000):
            op = InterviewOperation(
                session_id=sid,
                kind="transcribe",
                status="failed",
                active_slot=null(),
                idempotency_key=f"old-{index}",
                request_hash="old",
                completed_at=now(),
            )
            db.add(op)
            db.flush()
            db.add(
                TranscriptionResult(
                    operation_id=op.id,
                    consent_revision=1,
                    expires_at=now() - timedelta(days=1),
                    deadline_at=now(),
                    clock_restored=True,
                    encrypted_payload=None,
                )
            )
        db.commit()
    counts = {"queries": 0, "loaded_objects": 0}
    with SessionLocal() as db:

        def query(*args):
            counts["queries"] += 1

        def loaded(*args):
            counts["loaded_objects"] += 1

        event.listen(db.get_bind(), "before_cursor_execute", query)
        event.listen(db, "loaded_as_persistent", loaded)
        started = time.perf_counter()
        try:
            voice.recover(db, uid)
        finally:
            counts["milliseconds"] = round((time.perf_counter() - started) * 1000, 3)
            event.remove(db.get_bind(), "before_cursor_execute", query)
            event.remove(db, "loaded_as_persistent", loaded)
    Path("docs/verification/pre-stage8/cleanup-measurement.json").write_text(
        json.dumps(counts, indent=2)
    )
    assert counts["queries"] <= 2 and counts["loaded_objects"] <= 1


def test_advanced_application_without_resources_across_roles():
    from app.learning.planner import plan
    from app.learning.schemas import Knowledge
    from app.roles.catalog import get_active_roles

    for role in get_active_roles():
        topics = [t.id for c in role.competencies for t in c.subtopics]
        knowledge = [
            Knowledge(topic_id=t, state="demonstrated", source_status="synthetic") for t in topics
        ]
        result = plan(role.id, knowledge, 2400, resources=())
        assert any(a.kind == "advanced" and a.resource_id is None for a in result.actions), role.id
        assert all(a.kind in {"advanced", "planned_reassessment"} for a in result.actions)
        assert result == plan(role.id, knowledge, 2400, resources=())
        assert result.estimated_minutes <= 2400
        for item in result.actions:
            assert "not available in Stage 5" not in item.instructions
        weak = [k.model_copy(update={"state": "supported_weakness"}) for k in knowledge]
        assert not plan(role.id, weak, 2400, resources=()).actions


def test_capability_modes_are_honest(client, monkeypatch, tmp_path):
    from app.application import transcription
    from app.config import get_settings

    from tests.conftest import auth_header

    h = auth_header(client)
    monkeypatch.setenv("INTERVIEWFORGE_ASR_ENGINE", "disabled")
    get_settings.cache_clear()
    assert client.get("/api/voice/capabilities", headers=h).json()["availability"] == "disabled"
    monkeypatch.setenv("INTERVIEWFORGE_ASR_ENGINE", "faster-whisper")
    monkeypatch.setenv("HF_HUB_CACHE", str(tmp_path / "empty-cache"))
    get_settings.cache_clear()
    assert client.get("/api/voice/capabilities", headers=h).json()["model_cached"] is False
    monkeypatch.setattr(transcription, "find_spec", lambda name: None)
    value = client.get("/api/voice/capabilities", headers=h).json()
    assert value["availability"] == "dependency_unavailable" and not value["dependency_available"]


def test_old_learning_snapshot_survives_new_generation_and_replanning(client, monkeypatch):
    from app.application import learning, learning_execution
    from app.infrastructure.models import LearningJourney, LearningPlan, User
    from app.learning import catalog, planner

    from tests.conftest import auth_header
    from tests.test_learning import request

    h = auth_header(client)
    uid = client.get("/api/auth/me", headers=h).json()["id"]
    with monkeypatch.context() as old:
        for module in (learning, catalog):
            old.setattr(module, "VERSION", "learning.2026-10-19.v1")
            old.setattr(module, "POLICY", "weekly-bundles.v1")
        old.setattr(planner, "POLICY", "weekly-bundles.v1")
        old.setattr(planner, "VERSION", "learning.2026-10-19.v1")
        response = client.post("/api/learning/plans", headers=h, json=request())
        assert response.status_code == 200, response.text
        original = response.json()
    with SessionLocal() as db:
        ciphertext = db.get(LearningPlan, original["id"]).encrypted_snapshot
    new = client.post(
        "/api/learning/plans", headers=h, json=request(idempotency_key="new-policy-request")
    )
    assert new.status_code == 200, new.text
    assert new.json()["id"] != original["id"]
    activated = client.post(
        f"/api/learning/plans/{original['id']}/activate",
        headers=h,
        json={"idempotency_key": "old-plan-activate"},
    )
    assert activated.status_code == 200, activated.text
    with SessionLocal() as db:
        journey = db.get(LearningJourney, activated.json()["id"])
        successor = learning_execution.publish(db, db.get(User, uid), journey, None)
        db.commit()
        assert db.get(LearningPlan, successor).catalog_version == catalog.VERSION
        assert db.get(LearningPlan, original["id"]).encrypted_snapshot == ciphertext
    assert client.get(f"/api/learning/plans/{original['id']}", headers=h).json() == original
