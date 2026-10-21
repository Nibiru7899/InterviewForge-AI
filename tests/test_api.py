from app.agents.contracts import CandidateProfileOutput, ProfileProject
from app.infrastructure.crypto import decrypt_text, encrypt_text
from app.infrastructure.database import SessionLocal
from app.infrastructure.models import (
    AgentCall,
    Resume,
    ResumeProject,
    ResumeSpan,
    ResumeVersion,
    User,
)
from app.resumes.projects import (
    create_project_candidates,
    project_payload,
    replace_unconfirmed_with_profile_projects,
)
from app.resumes.service import redact_pii

from tests.conftest import auth_header


def test_auth_and_role_catalog_are_protected(client) -> None:
    assert client.get("/api/roles").status_code == 401
    headers = auth_header(client)
    response = client.get("/api/roles", headers=headers)
    assert response.status_code == 200
    assert len(response.json()) == 3


def test_encryption_round_trip_does_not_store_plain_text() -> None:
    ciphertext = encrypt_text("candidate@example.com")
    assert ciphertext != "candidate@example.com"
    assert decrypt_text(ciphertext) == "candidate@example.com"


def test_resume_redaction_removes_email_and_phone() -> None:
    result = redact_pii("Reach Ada at ada@example.com or +91 98765 43210.")
    assert "ada@example.com" not in result
    assert "98765" not in result
    assert "[EMAIL REDACTED]" in result
    assert "[PHONE REDACTED]" in result


def test_resume_upload_rejects_unsupported_content(client) -> None:
    response = client.post(
        "/api/resumes",
        headers=auth_header(client),
        files={"file": ("resume.txt", b"plain text", "text/plain")},
    )
    assert response.status_code == 415


def test_project_extraction_uses_only_the_projects_section(client) -> None:
    auth_header(client)
    text = (
        "Summary\nBackend engineer\nProjects\nAtlas | FastAPI, PostgreSQL\n"
        "Built the API and caching layer\nEducation\nB.Tech"
    )
    db = SessionLocal()
    try:
        user = db.query(User).filter_by(email="candidate@example.com").one()
        resume = Resume(
            user_id=user.id,
            original_filename="resume.pdf",
            mime_type="application/pdf",
            encrypted_redacted_text=encrypt_text(text),
        )
        db.add(resume)
        db.flush()
        version = ResumeVersion(
            resume_id=resume.id, encrypted_redacted_text=encrypt_text(text), source_hash="e" * 64
        )
        db.add(version)
        db.flush()
        cursor = 0
        for index, line in enumerate(text.splitlines()):
            start = text.find(line, cursor)
            db.add(
                ResumeSpan(
                    id=f"{version.id}:line:{index}",
                    resume_version_id=version.id,
                    start_offset=start,
                    end_offset=start + len(line),
                )
            )
            cursor = start + len(line)
        db.flush()
        create_project_candidates(db, version, text)
        db.flush()
        projects = db.query(ResumeProject).filter_by(resume_version_id=version.id).all()
        assert len(projects) == 1
        payload = project_payload(projects[0])
        assert payload["name"] == "Atlas"
        assert "caching layer" in str(payload["description"])
        assert "Backend engineer" not in str(payload["description"])
        assert payload["technologies"] == ["FastAPI", "PostgreSQL"]
    finally:
        db.close()


def test_profile_projects_require_grounded_claims_and_valid_spans(client) -> None:
    auth_header(client)
    text = "Projects\nAtlas | FastAPI\nBuilt API endpoints and stored data in PostgreSQL"
    db = SessionLocal()
    try:
        user = db.query(User).filter_by(email="candidate@example.com").one()
        resume = Resume(
            user_id=user.id,
            original_filename="resume.pdf",
            mime_type="application/pdf",
            encrypted_redacted_text=encrypt_text(text),
        )
        db.add(resume)
        db.flush()
        version = ResumeVersion(
            resume_id=resume.id,
            encrypted_redacted_text=encrypt_text(text),
            source_hash="f" * 64,
        )
        db.add(version)
        db.flush()
        span_id = f"{version.id}:project"
        db.add(
            ResumeSpan(
                id=span_id,
                resume_version_id=version.id,
                start_offset=9,
                end_offset=len(text),
            )
        )
        db.flush()
        profile = CandidateProfileOutput(
            projects=[
                ProfileProject(
                    name="Atlas",
                    description="Built API endpoints",
                    technologies=["FastAPI", "PostgreSQL"],
                    contribution="stored data",
                    span_ids=[span_id],
                ),
                ProfileProject(
                    name="Invented Kubernetes Platform",
                    technologies=["Kubernetes"],
                    span_ids=[span_id],
                ),
            ]
        )
        assert replace_unconfirmed_with_profile_projects(db, version, text, profile) == 1
        db.flush()
        projects = db.query(ResumeProject).filter_by(resume_version_id=version.id).all()
        assert len(projects) == 1
        assert project_payload(projects[0])["name"] == "Atlas"
        assert projects[0].extraction_source == "model"
    finally:
        db.close()


def test_confirmation_creates_immutable_redacted_versions(client) -> None:
    headers = auth_header(client)
    db = SessionLocal()
    try:
        user = db.query(User).filter_by(email="candidate@example.com").one()
        resume = Resume(
            user_id=user.id,
            original_filename="resume.pdf",
            mime_type="application/pdf",
            encrypted_redacted_text=encrypt_text("Initial redacted content"),
        )
        db.add(resume)
        db.commit()
        resume_id = resume.id
    finally:
        db.close()
    for content in ("First edit ada@example.com", "Second edit +91 98765 43210"):
        assert (
            client.post(
                f"/api/resumes/{resume_id}/confirm",
                headers=headers,
                json={"corrected_redacted_text": content},
            ).status_code
            == 200
        )
    db = SessionLocal()
    try:
        versions = db.query(ResumeVersion).filter_by(resume_id=resume_id).all()
        values = [decrypt_text(version.encrypted_redacted_text) for version in versions]
        assert len(values) == 2
        assert all("ada@example.com" not in value and "98765" not in value for value in values)
    finally:
        db.close()


def test_session_initializes_neutral_states_after_confirmed_resume(client) -> None:
    headers = auth_header(client)
    db = SessionLocal()
    try:
        user = db.query(User).filter_by(email="candidate@example.com").one()
        resume = Resume(
            user_id=user.id,
            original_filename="resume.pdf",
            mime_type="application/pdf",
            encrypted_redacted_text=encrypt_text("Python and FastAPI"),
        )
        db.add(resume)
        db.flush()
        version = ResumeVersion(
            resume_id=resume.id,
            encrypted_redacted_text=encrypt_text("Python and FastAPI"),
            source_hash="a" * 64,
        )
        db.add(version)
        db.flush()
        resume.confirmed_version_id = version.id
        db.commit()
        resume_id = resume.id
    finally:
        db.close()
    response = client.post(
        "/api/sessions",
        headers=headers,
        json={"resume_id": resume_id, "role_id": "backend-engineer"},
    )
    assert response.status_code == 201
    body = response.json()
    assert body["status"] == "ready"
    assert body["competency_count"] == 8
    db = SessionLocal()
    try:
        from app.infrastructure.models import SessionCompetencyState

        states = db.query(SessionCompetencyState).filter_by(session_id=body["id"]).all()
        assert all(item.mastery == 0.5 and item.uncertainty == 1.0 for item in states)
    finally:
        db.close()


def test_candidate_cannot_read_another_candidates_session(client) -> None:
    headers_one = auth_header(client, "one@example.com")
    headers_two = auth_header(client, "two@example.com")
    assert headers_one != headers_two
    assert client.get("/api/sessions/not-theirs", headers=headers_two).status_code == 404


def test_live_interview_uses_safe_fallback_without_hosted_consent(client) -> None:
    headers = auth_header(client)
    db = SessionLocal()
    try:
        user = db.query(User).filter_by(email="candidate@example.com").one()
        resume = Resume(
            user_id=user.id,
            original_filename="resume.pdf",
            mime_type="application/pdf",
            encrypted_redacted_text=encrypt_text("Built APIs with Python."),
        )
        db.add(resume)
        db.flush()
        version = ResumeVersion(
            resume_id=resume.id,
            encrypted_redacted_text=encrypt_text("Built APIs with Python."),
            source_hash="b" * 64,
        )
        db.add(version)
        db.flush()
        resume.confirmed_version_id = version.id
        db.commit()
        resume_id = resume.id
    finally:
        db.close()
    created = client.post(
        "/api/sessions",
        headers=headers,
        json={"resume_id": resume_id, "role_id": "backend-engineer"},
    )
    assert created.status_code == 201
    live = client.post(f"/api/sessions/{created.json()['id']}/start", headers=headers)
    assert live.status_code == 200
    body = live.json()
    assert body["status"] == "active"
    assert body["turn"] and "mastery" not in body and "utility" not in body


def test_completion_report_recovery_privacy_and_clarification(client) -> None:
    headers = auth_header(client)
    db = SessionLocal()
    try:
        user = db.query(User).filter_by(email="candidate@example.com").one()
        resume = Resume(
            user_id=user.id,
            original_filename="resume.pdf",
            mime_type="application/pdf",
            encrypted_redacted_text=encrypt_text("Designed resilient Python APIs."),
        )
        db.add(resume)
        db.flush()
        version = ResumeVersion(
            resume_id=resume.id,
            encrypted_redacted_text=encrypt_text("Designed resilient Python APIs."),
            source_hash="c" * 64,
        )
        db.add(version)
        db.flush()
        db.add(
            AgentCall(
                resume_version_id=version.id,
                agent_role="profile",
                model_id="offline-fake",
                outcome="success",
            )
        )
        resume.confirmed_version_id = version.id
        db.commit()
        resume_id, version_id = resume.id, version.id
    finally:
        db.close()

    created = client.post(
        "/api/sessions",
        headers=headers,
        json={"resume_id": resume_id, "role_id": "backend-engineer"},
    )
    session_id = created.json()["id"]
    assert client.get("/api/resumes", headers=headers).json()[0]["is_confirmed"] is True
    assert client.get("/api/sessions", headers=headers).json()[0]["id"] == session_id
    assert client.post(f"/api/sessions/{session_id}/start", headers=headers).status_code == 200
    clarification = client.post(
        f"/api/sessions/{session_id}/clarifications",
        headers=headers,
        json={"request": "Please restate it."},
    )
    assert clarification.status_code == 200
    assert clarification.json()["clarification"].startswith("Restated:")
    assert (
        client.post(f"/api/sessions/{session_id}/pause", headers=headers).json()["status"]
        == "paused"
    )
    assert (
        client.post(f"/api/sessions/{session_id}/resume", headers=headers).json()["status"]
        == "active"
    )
    assert (
        client.post(f"/api/sessions/{session_id}/finish", headers=headers).json()["status"]
        == "completed"
    )
    report = client.get(f"/api/sessions/{session_id}/report", headers=headers)
    assert report.status_code == 200
    assert report.json()["competencies"]
    assert all(item["status"] == "not_assessed" for item in report.json()["competencies"])
    assert client.get("/api/progress", headers=headers).json() == []
    exported = client.get("/api/privacy/export", headers=headers).json()
    assert exported["sessions"][0]["id"] == session_id
    assert (
        client.request(
            "DELETE", "/api/privacy/account", headers=headers, json={"password": "wrong-password"}
        ).status_code
        == 401
    )
    assert (
        client.request(
            "DELETE",
            "/api/privacy/account",
            headers=headers,
            json={"password": "secure-password-123"},
        ).status_code
        == 204
    )
    assert client.get("/api/auth/me", headers=headers).status_code == 401
    db = SessionLocal()
    try:
        assert db.query(AgentCall).filter_by(resume_version_id=version_id).count() == 0
    finally:
        db.close()


def test_model_readiness_is_safe_and_does_not_reveal_model_ids(client) -> None:
    response = client.get("/api/models/readiness", headers=auth_header(client))
    assert response.status_code == 200
    body = response.json()
    serialized = str(body)
    assert "api_key" not in serialized
    assert "google/" not in serialized and "nex-agi/" not in serialized


def test_project_mode_requires_an_owned_confirmed_project(client) -> None:
    headers = auth_header(client)
    db = SessionLocal()
    try:
        user = db.query(User).filter_by(email="candidate@example.com").one()
        resume = Resume(
            user_id=user.id,
            original_filename="resume.pdf",
            mime_type="application/pdf",
            encrypted_redacted_text=encrypt_text("Project Atlas: FastAPI service on PostgreSQL"),
        )
        db.add(resume)
        db.flush()
        version = ResumeVersion(
            resume_id=resume.id,
            encrypted_redacted_text=encrypt_text("Project Atlas: FastAPI service on PostgreSQL"),
            source_hash="d" * 64,
        )
        db.add(version)
        db.flush()
        resume.confirmed_version_id = version.id
        project = ResumeProject(
            resume_version_id=version.id,
            encrypted_payload=encrypt_text(
                '{"name":"Atlas","description":"FastAPI service",'
                '"technologies":["FastAPI"],"contribution":"API design",'
                '"architecture":"PostgreSQL backend","outcomes":[],"metrics":[],'
                '"uncertainties":[]}'
            ),
            source_span_ids=["span-1"],
        )
        db.add(project)
        db.commit()
        resume_id, project_id = resume.id, project.id
    finally:
        db.close()

    rejected = client.post(
        "/api/sessions",
        headers=headers,
        json={
            "resume_id": resume_id,
            "mode": "project_deep_dive",
            "project_id": project_id,
        },
    )
    assert rejected.status_code == 409
    confirmed = client.post(
        f"/api/resumes/{resume_id}/projects/{project_id}/confirm", headers=headers
    )
    assert confirmed.status_code == 200
    created = client.post(
        "/api/sessions",
        headers=headers,
        json={
            "resume_id": resume_id,
            "mode": "project_deep_dive",
            "project_id": project_id,
        },
    )
    assert created.status_code == 201
    assert created.json()["mode"] == "project_deep_dive"
    assert created.json()["role_id"] is None
    assert created.json()["display_title"] == "Atlas"
    live = client.post(f"/api/sessions/{created.json()['id']}/start", headers=headers).json()
    assert live["question_budget"] == 7
    assert live["time_budget_seconds"] == 1500
    assert live["project_name"] == "Atlas"
    assert live["generation_state"] == "standard_fallback"
    finished = client.post(f"/api/sessions/{created.json()['id']}/finish", headers=headers)
    assert finished.status_code == 200
    report = client.get(f"/api/sessions/{created.json()['id']}/report", headers=headers).json()
    assert report["role_id"] is None
    assert report["display_title"] == "Atlas"
    assert report["skill_gaps"] == []
    assert all(
        item["reason"]
        in {
            "This area was not reached during the session.",
            "The available answers are not sufficient to classify this area as a strength or gap.",
        }
        for item in report["coverage_limitations"]
        if item["competency_id"] != "session_scope"
    )
    scope = next(
        item for item in report["coverage_limitations"] if item["competency_id"] == "session_scope"
    )
    assert "7-question budget" in scope["reason"]
    assert "unassessed dimensions are not weaknesses" in scope["reason"]


def test_verified_skill_gap_can_start_focused_practice(client) -> None:
    headers = auth_header(client)
    db = SessionLocal()
    try:
        user = db.query(User).filter_by(email="candidate@example.com").one()
        resume = Resume(
            user_id=user.id,
            original_filename="resume.pdf",
            mime_type="application/pdf",
            encrypted_redacted_text=encrypt_text("Python backend work"),
        )
        db.add(resume)
        db.flush()
        version = ResumeVersion(
            resume_id=resume.id,
            encrypted_redacted_text=encrypt_text("Python backend work"),
            source_hash="e" * 64,
        )
        db.add(version)
        db.flush()
        resume.confirmed_version_id = version.id
        db.commit()
        resume_id = resume.id
    finally:
        db.close()
    created = client.post(
        "/api/sessions",
        headers=headers,
        json={"resume_id": resume_id, "role_id": "backend-engineer"},
    ).json()
    db = SessionLocal()
    try:
        from app.infrastructure.models import AssessmentSession, SessionCompetencyState

        session = db.get(AssessmentSession, created["id"])
        state = (
            db.query(SessionCompetencyState)
            .filter_by(session_id=session.id, competency_id="backend.python")
            .one()
        )
        state.mastery = 0.3
        state.uncertainty = 0.2
        state.evidence_count = 2
        state.independent_evidence_count = 2
        # Final gaps require actual independent validated rows, not just edited counters.
        from app.assessment.questions import get_questions
        from app.infrastructure.models import CompetencyEvidence, InterviewTurn

        for index, question in enumerate(
            [
                item
                for item in get_questions("backend-engineer")
                if item.primary_competency_id == "backend.python"
            ][:2],
            start=1,
        ):
            answer = "I could not explain the mechanism."
            turn = InterviewTurn(
                session_id=session.id,
                sequence=index,
                question_id=question.id,
                question_version=question.version,
                primary_competency_id="backend.python",
                encrypted_question=encrypt_text(question.template),
                encrypted_answer=encrypt_text(answer),
                status="evaluated",
            )
            db.add(turn)
            db.flush()
            db.add(
                CompetencyEvidence(
                    session_id=session.id,
                    turn_id=turn.id,
                    competency_id="backend.python",
                    criterion_id="aggregate",
                    novelty_family=question.novelty_family,
                    score=0.25,
                    reliability=0.9,
                    start_offset=0,
                    end_offset=len(answer),
                    encrypted_quote=encrypt_text(answer),
                )
            )
        session.status = "completed"
        session.stopping_reason = "candidate_finished"
        db.commit()
    finally:
        db.close()
    report = client.get(f"/api/sessions/{created['id']}/report", headers=headers).json()
    assert report["skill_gaps"][0]["competency_id"] == "backend.python"
    assert any(item["competency_id"] != "backend.python" for item in report["coverage_limitations"])
    focused = client.post(
        f"/api/sessions/{created['id']}/skill-gaps/backend.python/practice",
        headers=headers,
    )
    assert focused.status_code == 201
    body = focused.json()
    assert body["mode"] == "skill_gap_focus"
    assert body["parent_session_id"] == created["id"]
    assert body["target_competency_names"] == ["Python and programming"]
