"""Synthetic ownership/recovery tests; actual inference evidence lives in stage7 benchmark."""

import threading
import time
from datetime import timedelta
from pathlib import Path

import pytest
from app.application.asr_worker import Supervisor
from app.infrastructure.database import SessionLocal
from app.infrastructure.models import InterviewOperation, TranscriptionResult, VoiceConsent, now
from fastapi import HTTPException
from sqlalchemy import select

from tests.conftest import auth_header
from tests.test_objectives_revision import confirmed_resume, role_session


def setup_voice(client):
    h = auth_header(client)
    sid = role_session(client, h, confirmed_resume(client, h))
    assert client.post(f"/api/sessions/{sid}/start", headers=h).status_code == 200
    assert (
        client.put(
            "/api/voice/consent", headers=h, json={"enabled": True, "revision": 0}
        ).status_code
        == 200
    )
    return h, sid


def fake(audio, identity=None):
    return {
        "text": "I test API retries.",
        "audio_seconds": 2,
        "processing_ms": 10,
        "real_time_factor": 0.005,
    }


def test_consent_idempotency_recovery_conflict_and_cancel(client, monkeypatch):
    h, sid = setup_voice(client)
    monkeypatch.setattr("app.api.routes.transcribe", fake)
    url = f"/api/sessions/{sid}/transcriptions"
    headers = {**h, "Content-Type": "audio/wav", "Idempotency-Key": "same-recording-key"}
    first = client.post(url, headers=headers, content=b"fake-provider-input")
    assert first.status_code == 200, first.text
    assert (
        client.post(url, headers=headers, content=b"fake-provider-input").json()["text"]
        == first.json()["text"]
    )
    assert client.post(url, headers=headers, content=b"different").status_code == 409
    assert client.get(url + "/same-recording-key", headers=h).json()["text"] == first.json()["text"]
    with SessionLocal() as db:
        row = db.scalar(select(TranscriptionResult))
        assert "API retries" not in row.encrypted_payload
        assert (
            db.scalar(
                select(InterviewOperation).where(InterviewOperation.id == row.operation_id)
            ).active_slot
            is None
        )
    assert client.delete(url + "/same-recording-key", headers=h).status_code == 200
    assert "text" not in client.get(url + "/same-recording-key", headers=h).json()
    assert client.post(url, headers=headers, content=b"fake-provider-input").status_code == 409
    other = auth_header(client, "other-voice@example.com")
    assert client.get(url + "/same-recording-key", headers=other).status_code == 404


def test_revocation_preserves_typed_pipeline_and_rejects_late_result(client, monkeypatch):
    h, sid = setup_voice(client)
    entered, release = threading.Event(), threading.Event()

    def blocked(audio, identity=None):
        entered.set()
        release.wait(5)
        return fake(audio)

    monkeypatch.setattr("app.api.routes.transcribe", blocked)
    result = []
    thread = threading.Thread(
        target=lambda: result.append(
            client.post(
                f"/api/sessions/{sid}/transcriptions",
                headers={
                    **h,
                    "Content-Type": "audio/wav",
                    "Idempotency-Key": "revoke-active-recording",
                },
                content=b"fake-audio",
            )
        )
    )
    thread.start()
    assert entered.wait(5)
    assert (
        client.put(
            "/api/voice/consent", headers=h, json={"enabled": False, "revision": 1}
        ).status_code
        == 200
    )
    release.set()
    thread.join(5)
    assert result[0].status_code == 409
    assert (
        client.post(
            f"/api/sessions/{sid}/answers",
            headers=h,
            json={
                "answer": "Typed answer remains available.",
                "idempotency_key": "typed-after-revoke",
            },
        ).status_code
        == 200
    )


def sleeping_child(connection, model):
    connection.recv_bytes()
    time.sleep(10)


def test_process_timeout_kills_and_reaps():
    supervisor = Supervisor(target=sleeping_child)
    with pytest.raises(RuntimeError, match="timeout"):
        supervisor.run(b"audio", "timeout", "base.en", 0.2, 1024)
    assert supervisor.process is None and not supervisor.slot.locked()


def test_preupload_cancel_and_disabled_model_leave_no_answer(client, monkeypatch):
    h, sid = setup_voice(client)
    url = f"/api/sessions/{sid}/transcriptions"
    client.delete(url + "/cancel-before-upload", headers=h)
    assert (
        client.post(
            url,
            headers={**h, "Content-Type": "audio/wav", "Idempotency-Key": "cancel-before-upload"},
            content=b"audio",
        ).status_code
        == 409
    )

    def unavailable(*args):
        raise HTTPException(503, "Model unavailable")

    monkeypatch.setattr("app.api.routes.transcribe", unavailable)
    response = client.post(url, headers={**h, "Content-Type": "audio/wav"}, content=b"audio")
    assert response.status_code == 503
    live = client.get(f"/api/sessions/{sid}/live", headers=h).json()
    assert live["turn"] and live["status"] == "active"


def test_single_decoder_bounds_actual_audio():
    pytest.importorskip("av")
    from app.application.asr_worker import decode

    waveform, duration = decode(Path("docs/verification/stage7/controlled.wav").read_bytes())
    assert len(waveform) == round(duration * 16000) and 8 < duration < 9
    with pytest.raises(Exception):
        decode(b"not an audio file")


def test_expiry_restart_and_deletion(client, monkeypatch):
    from app.application.voice import housekeeping

    h, sid = setup_voice(client)
    monkeypatch.setattr("app.api.routes.transcribe", fake)
    url = f"/api/sessions/{sid}/transcriptions"
    response = client.post(
        url,
        headers={**h, "Content-Type": "audio/wav", "Idempotency-Key": "expiry-recovery-key"},
        content=b"fake",
    )
    assert response.status_code == 200
    housekeeping(restart=True)
    assert (
        client.get(url + "/expiry-recovery-key", headers=h).json()["text"] == "I test API retries."
    )
    with SessionLocal() as db:
        cache = db.scalar(select(TranscriptionResult))
        cache.expires_at = now() - timedelta(seconds=1)
        db.commit()
    assert client.get(url + "/expiry-recovery-key", headers=h).json()["status"] == "expired"
    with SessionLocal() as db:
        cache = db.scalar(select(TranscriptionResult))
        op = db.get(InterviewOperation, cache.operation_id)
        op.active_slot, op.status, op.lease_owner = 1, "running", "old-worker"
        cache.clock_restored = False
        db.commit()
    housekeeping(restart=True)
    with SessionLocal() as db:
        cache = db.scalar(select(TranscriptionResult))
        assert cache.clock_restored and cache.encrypted_payload is None
        assert db.get(InterviewOperation, cache.operation_id).active_slot is None
    assert (
        client.request(
            "DELETE", "/api/privacy/account", headers=h, json={"password": "secure-password-123"}
        ).status_code
        == 204
    )
    housekeeping()
    with SessionLocal() as db:
        assert db.scalar(select(TranscriptionResult)) is None
        assert db.scalar(select(VoiceConsent)) is None


def test_process_cancel_and_second_request_busy():
    supervisor = Supervisor(target=sleeping_child)
    failures = []

    def run():
        try:
            supervisor.run(b"audio", "cancel-me", "base.en", 10, 1024)
        except RuntimeError as error:
            failures.append(str(error))

    thread = threading.Thread(target=run)
    thread.start()
    for _ in range(100):
        if supervisor.current:
            break
        time.sleep(0.01)
    with pytest.raises(RuntimeError, match="busy"):
        supervisor.run(b"second", "other", "base.en", 1, 1024)
    supervisor.cancel("cancel-me")
    thread.join(5)
    assert not thread.is_alive() and failures == ["cancelled"]
    assert supervisor.process is None and not supervisor.slot.locked()


def test_local_consent_not_hosted_and_submission_consumes_cache(client, monkeypatch):
    h, sid = setup_voice(client)
    assert client.get("/api/consent", headers=h).json()["hosted_processing"] is False
    monkeypatch.setattr("app.api.routes.transcribe", fake)
    url = f"/api/sessions/{sid}/transcriptions"
    result = client.post(
        url,
        headers={**h, "Content-Type": "audio/wav", "Idempotency-Key": "consume-voice-cache"},
        content=b"fake",
    ).json()
    assert (
        client.post(
            f"/api/sessions/{sid}/answers",
            headers=h,
            json={"answer": result["text"], "idempotency_key": "confirmed-voice-answer"},
        ).status_code
        == 200
    )
    assert "text" not in client.get(url + "/consume-voice-cache", headers=h).json()


@pytest.mark.parametrize("kind", ["diagnostic", "planned_reassessment"])
def test_learning_session_uses_same_voice_input_boundary(client, monkeypatch, kind):
    from tests.test_learning_execution import activity_fixture

    h, _ = setup_voice(client)
    uid = client.get("/api/auth/me", headers=h).json()["id"]
    pid = activity_fixture(uid)
    view = client.post(
        f"/api/learning/plans/{pid}/activate",
        headers=h,
        json={"idempotency_key": "voice-learning-activate"},
    ).json()
    if kind == "planned_reassessment":
        for activity_kind in ["remediation", "exercise"]:
            task = next(t for t in view["tasks"] if t["action"]["kind"] == activity_kind)
            view = client.post(
                f"/api/learning/tasks/{task['id']}/activity",
                headers=h,
                json={
                    "kind": "completed",
                    "expected_revision": task["revision"],
                    "idempotency_key": "voice-complete-" + activity_kind,
                },
            ).json()
    task = next(t for t in view["tasks"] if t["action"]["kind"] == kind)
    started = client.post(
        f"/api/learning/tasks/{task['id']}/assessments",
        headers=h,
        json={"expected_revision": task["revision"], "idempotency_key": "voice-targeted-start"},
    ).json()
    sid = next(t["session_id"] for t in started["tasks"] if t["id"] == task["id"])
    assert client.post(f"/api/sessions/{sid}/start", headers=h).status_code == 200
    monkeypatch.setattr("app.api.routes.transcribe", fake)
    assert (
        client.post(
            f"/api/sessions/{sid}/transcriptions",
            headers={**h, "Content-Type": "audio/wav"},
            content=b"fake",
        ).status_code
        == 200
    )
