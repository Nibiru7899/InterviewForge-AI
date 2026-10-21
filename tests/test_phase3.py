import pytest
from app.application.job_targeting import map_job_description
from app.application.reports import _classification, _competency_fact, report_payload
from app.application.transcription import transcribe
from app.evals.research_benchmark import compare_policies
from app.infrastructure.crypto import decrypt_text, encrypt_text
from app.infrastructure.database import SessionLocal
from app.infrastructure.models import (
    AssessmentReport,
    AssessmentSession,
    CompetencyEvidence,
    SessionCompetencyState,
)
from app.roles.catalog import get_role
from fastapi import HTTPException
from sqlalchemy import select

from tests.conftest import auth_header
from tests.test_gap_logic import _state
from tests.test_objectives_revision import confirmed_resume, role_session


def test_jd_maps_only_existing_topics_and_changes_importance_not_mastery(client):
    headers = auth_header(client)
    resume_id = confirmed_resume(client, headers)
    role = get_role("backend-engineer")
    mapped = map_job_description(
        "Required PostgreSQL and Python\nPreferred Kubernetes\nQuantum optics", role
    )
    assert "backend.databases" in mapped["multipliers"]
    assert "Quantum optics" in mapped["limitations"]
    response = client.post(
        "/api/sessions",
        headers=headers,
        json={
            "role_id": role.id,
            "resume_id": resume_id,
            "job_description": "Required PostgreSQL\nQuantum optics",
        },
    )
    assert response.status_code == 201
    with SessionLocal() as db:
        session = db.get(AssessmentSession, response.json()["id"])
        assert "Quantum" not in session.encrypted_job_description
        assert "Quantum" in decrypt_text(session.encrypted_job_description)
        states = list(
            db.scalars(
                select(SessionCompetencyState).where(
                    SessionCompetencyState.session_id == session.id
                )
            )
        )
        assert all(item.mastery == 0.5 and item.uncertainty == 1 for item in states)
        database = next(item for item in states if item.competency_id == "backend.databases")
        assert database.role_importance == pytest.approx(role.competencies[2].importance * 1.35)
    assert "job_description" not in response.json()
    export = client.get("/api/privacy/export", headers=headers).json()
    assert export["sessions"][0]["job_description"].endswith("Quantum optics")


def test_asr_success_in_memory_and_non_scoring(monkeypatch):
    from app.application import transcription

    monkeypatch.setattr(
        transcription.supervisor,
        "run",
        lambda *args: {
            "text": "I tested API retries.",
            "audio_seconds": 2,
            "processing_ms": 10,
            "real_time_factor": 0.005,
        },
    )
    result = transcribe(b"synthetic-audio")
    assert result["text"] == "I tested API retries."
    assert result["real_time_factor"] is not None
    assert not {"mastery", "score", "accent", "emotion"} & result.keys()


def test_asr_failure_and_timeout_leave_no_state(monkeypatch):
    from app.application import transcription

    def unavailable(*args):
        return {"error": "model_unavailable"}

    monkeypatch.setattr(transcription.supervisor, "run", unavailable)
    with pytest.raises(HTTPException) as failure:
        transcribe(b"audio")
    assert failure.value.status_code == 503

    def timed_out(*args):
        raise RuntimeError("timeout")

    monkeypatch.setattr(transcription.supervisor, "run", timed_out)
    with pytest.raises(HTTPException) as failure:
        transcribe(b"audio")
    assert failure.value.status_code == 504
    # Native process termination and capacity recovery are exercised in test_stage7_voice.


def test_voice_endpoint_ownership_and_transcript_reuses_answer_pipeline(client, monkeypatch):
    from app.application import transcription

    headers = auth_header(client)
    session_id = role_session(client, headers, confirmed_resume(client, headers))
    client.post(f"/api/sessions/{session_id}/start", headers=headers)
    other = auth_header(client, "other@example.com")
    url = f"/api/sessions/{session_id}/transcriptions"
    assert (
        client.post(
            url, headers={**other, "Content-Type": "audio/webm"}, content=b"audio"
        ).status_code
        == 404
    )
    monkeypatch.setattr(
        transcription.supervisor,
        "run",
        lambda *args: {
            "text": "I verify ownership before updates.",
            "audio_seconds": 2,
            "processing_ms": 10,
            "real_time_factor": 0.005,
        },
    )
    client.put("/api/voice/consent", headers=headers, json={"enabled": True, "revision": 0})
    response = client.post(url, headers={**headers, "Content-Type": "audio/webm"}, content=b"audio")
    assert response.status_code == 200
    answer = response.json()["text"]
    response = client.post(
        f"/api/sessions/{session_id}/answers",
        headers=headers,
        json={
            "answer": answer,
            "idempotency_key": "voice-text-equivalent",
        },
    )
    assert response.status_code == 200
    export = client.get("/api/privacy/export", headers=headers).json()
    assert export["turns"][0]["answer"] == answer
    assert "audio" not in export


@pytest.mark.parametrize(
    "values,expected",
    [
        ({"evidence_count": 0}, "not_assessed"),
        (
            {"mastery": 0.9, "uncertainty": 0.6, "independent_evidence_count": 2},
            "insufficient_evidence",
        ),
        (
            {"mastery": 0.5, "uncertainty": 0.2, "independent_evidence_count": 2},
            "below_target_estimate",
        ),
        ({"mastery": 0.75, "uncertainty": 0.2, "independent_evidence_count": 2}, "meets_target"),
        (
            {"mastery": 0.90, "uncertainty": 0.12, "independent_evidence_count": 2},
            "demonstrated_strength",
        ),
    ],
)
def test_report_thresholds(values, expected):
    assert _classification(_state(**values), project_mode=True) == expected


def test_new_report_fields_and_historical_facts_are_immutable():
    state = _state(
        mastery=0.3, uncertainty=0.2, independent_evidence_count=2, contradiction_count=0
    )
    evidence = CompetencyEvidence(
        score=0.2,
        reliability=0.9,
        novelty_family="boundary",
        encrypted_quote=encrypt_text("I do not know"),
    )
    second = CompetencyEvidence(
        score=0.2,
        reliability=0.9,
        novelty_family="failure",
        encrypted_quote=encrypt_text("I did not verify the failure"),
    )
    fact = _competency_fact(
        state,
        name="Architecture",
        target=0.7,
        minimum_evidence=2,
        project_mode=True,
        evidence=[evidence, second],
        signals={"gaps": ["Component boundaries"], "misconceptions": []},
    )
    assert fact["presentation_status"] == "IMPROVEMENT_AREA"
    assert fact["missing_concepts"] == ["Component boundaries"]
    original = {"competencies": [{"name": "Historical"}]}
    report = AssessmentReport(facts=original, encrypted_narrative=encrypt_text("Historical"))
    payload = report_payload(report)
    assert "assessment_basis" in payload["competencies"][0]
    assert "assessment_basis" not in original["competencies"][0]


def test_completed_audit_claims_and_human_study_are_not_fabricated(client):
    headers = auth_header(client)
    session_id = role_session(client, headers, confirmed_resume(client, headers))
    url = f"/api/sessions/{session_id}"
    assert client.get(url + "/research-export", headers=headers).status_code == 409
    client.post(url + "/start", headers=headers)
    client.post(url + "/finish", headers=headers)
    report = client.get(url + "/report", headers=headers).json()
    assert report["question_audit"][0]["factors"]["uncertainty_snapshot"] == 1
    assert all(item["status"] == "INSUFFICIENT_EVIDENCE" for item in report["resume_claims"])
    study = client.get(url + "/research-export", headers=headers).json()
    assert study["metrics"]["model_requests"] == 0
    assert all(value is None for value in study["review_rows"][0]["ratings"].values())
    other = auth_header(client, "review-other@example.com")
    assert client.get(url + "/research-export", headers=other).status_code == 404


def test_four_strategy_benchmark_is_repeatable_and_declares_missing_measurements():
    results = compare_policies()
    assert results == compare_policies()
    assert len(results["runs"]) == 12
    assert len(results["summaries"]) == 4
    assert all(
        item["model_requests"] == 0 and item["p50_model_latency_ms"] is None
        for item in results["runs"]
    )


def test_report_counters_without_independent_rows_cannot_create_a_gap():
    state = _state(mastery=0.2, uncertainty=0.1, independent_evidence_count=2)
    assert _classification(state, aggregate_evidence=[]) == "insufficient_evidence"


def test_audio_duration_is_bounded_before_model_loading(monkeypatch):
    import io
    import wave

    pytest.importorskip("av")
    from app.application.asr_worker import decode

    audio = io.BytesIO()
    with wave.open(audio, "wb") as output:
        output.setnchannels(1)
        output.setsampwidth(2)
        output.setframerate(16000)
        output.writeframes(b"\0\0" * (91 * 16000))
    with pytest.raises(ValueError, match="duration_limit"):
        decode(audio.getvalue())
