"""Stage 2 acceptance: real API, synthetic users and isolated persistence."""

import pytest
from app.application.interviews import _objective_question
from app.application.job_targeting import map_job_description
from app.assessment.objectives import METHODS, Objective, validate_objective
from app.assessment.questions import get_questions
from app.infrastructure.database import SessionLocal
from app.infrastructure.models import (
    AssessmentSession,
    CandidateProfile,
    Resume,
    SessionCompetencyState,
)
from app.roles.catalog import get_active_roles, get_role
from app.roles.openings import OPENINGS
from app.roles.shared import SHARED_CONCEPTS
from conftest import auth_header
from sqlalchemy import func, select
from test_hardening_part1 import migration_database, seed_context
from test_objectives_revision import confirmed_resume


@pytest.mark.parametrize("role", get_active_roles(), ids=lambda r: r.id)
def test_role_without_resume_starts_accessible_and_survives_refresh(client, role):
    headers = auth_header(client)
    response = client.post("/api/sessions", headers=headers, json={"role_id": role.id})
    assert response.status_code == 201, response.text
    session_id = response.json()["id"]
    started = client.post(f"/api/sessions/{session_id}/start", headers=headers)
    assert started.status_code == 200, started.text
    live = started.json()
    assert live["turn"] and live["question_number"] == 1
    assert (
        client.get(f"/api/sessions/{session_id}/live", headers=headers).json()["turn"]
        == live["turn"]
    )
    with SessionLocal() as db:
        assert db.get(AssessmentSession, session_id).resume_version_id is None
        assert db.scalar(select(func.count()).select_from(Resume)) == 0
        assert (
            db.scalar(
                select(CandidateProfile).where(CandidateProfile.session_id == session_id)
            ).source
            == "no_resume"
        )
        states = db.scalars(
            select(SessionCompetencyState).where(SessionCompetencyState.session_id == session_id)
        ).all()
        assert all(s.mastery == 0.5 and s.evidence_count == 0 for s in states)
    client.post(f"/api/sessions/{session_id}/finish", headers=headers)
    assert client.get(f"/api/sessions/{session_id}/report", headers=headers).status_code == 200
    other = auth_header(client, "other@example.com")
    assert client.get(f"/api/sessions/{session_id}/live", headers=other).status_code == 404


@pytest.mark.parametrize("mode", ["project_deep_dive", "combined_adaptive"])
def test_project_modes_still_require_real_confirmed_context(client, mode):
    headers = auth_header(client)
    response = client.post(
        "/api/sessions",
        headers=headers,
        json={
            "mode": mode,
            **({"role_id": "backend-engineer"} if mode == "combined_adaptive" else {}),
        },
    )
    assert response.status_code == 422


def test_supplied_resume_must_be_owned_even_when_optional(client):
    owner = auth_header(client)
    resume_id = confirmed_resume(client, owner)
    other = auth_header(client, "other@example.com")
    assert (
        client.post(
            "/api/sessions",
            headers=other,
            json={"role_id": "backend-engineer", "resume_id": resume_id},
        ).status_code
        == 404
    )


def test_jd_scope_and_confirmed_snapshot_do_not_infer_mastery(client):
    role = get_role("backend-engineer")
    text = (
        "Our stack uses Python\nRequired: PostgreSQL\nPreferred: Redis\n"
        "May use FastAPI\nQuantum optics"
    )
    mapping = map_job_description(text, role)
    assert [r["kind"] for r in mapping["requirements"]] == [
        "contextual",
        "required",
        "preferred",
        "ambiguous",
        "preferred",
    ]
    assert "backend.python" not in mapping["multipliers"]
    assert mapping["requirements"][-1]["disposition"] == "unmapped"
    headers = auth_header(client)
    preview = client.post(
        "/api/job-targeting/preview", headers=headers, json={"role_id": role.id, "text": text}
    ).json()
    payload = {"role_id": role.id, "job_description": text, "job_target_digest": preview["digest"]}
    created = client.post("/api/sessions", headers=headers, json=payload)
    assert created.status_code == 201, created.text
    with SessionLocal() as db:
        session = db.get(AssessmentSession, created.json()["id"])
        assert session.job_targeting["confirmation"] == "reviewed_digest"
        assert session.job_targeting["version"] == "jd.v2"
        assert all(s.mastery == 0.5 for s in session.skill_states)
        from app.application.report_audit import reviewed_targeting

        snapshot = reviewed_targeting(session, role)
        assert snapshot["requirements"] == mapping["requirements"]
        assert "Quantum" not in session.job_targeting["encrypted_review"]
    payload["job_description"] += " changed"
    assert client.post("/api/sessions", headers=headers, json=payload).status_code == 409


def test_role_objectives_have_evidence_rubrics_and_valid_crosswalk():
    all_topics = {t.id for r in get_active_roles() for c in r.competencies for t in c.subtopics}
    assert all(t in all_topics for topics in SHARED_CONCEPTS.values() for t in topics)
    for role in get_active_roles():
        questions = get_questions(role.id)
        for competency in role.competencies:
            assert (
                competency.subtopics
                and competency.expected_evidence
                and competency.difficulty_anchors
            )
            reference = next(q for q in questions if q.primary_competency_id == competency.id)
            for topic in competency.subtopics:
                for method in METHODS:
                    objective = Objective(
                        competency.id,
                        topic,
                        method,
                        "normal_operation",
                        0.35,
                        "switch_competency",
                        None,
                    )
                    question = _objective_question(reference, objective, None)
                    assert question.rubric and sum(
                        c.weight for c in question.rubric
                    ) == pytest.approx(1)
                    assert not validate_objective(question.template, objective, None)
        opening_id, wording = OPENINGS[role.id]
        topic = next(t for c in role.competencies for t in c.subtopics if t.id == opening_id)
        objective = Objective(
            opening_id.rsplit(".", 1)[0],
            topic,
            "mechanism",
            "normal_operation",
            0.35,
            "diagnostic_opening",
            None,
        )
        assert not validate_objective(wording, objective, None)


def test_nullable_resume_migration_preserves_legacy_context(tmp_path, monkeypatch):
    from alembic import command
    from alembic.config import Config
    from sqlalchemy import inspect, text

    engine = migration_database(tmp_path, monkeypatch, "0013_session_project_snapshot")
    seed_context(engine)
    command.upgrade(Config("alembic.ini"), "head")
    assert next(
        c
        for c in inspect(engine).get_columns("assessment_sessions")
        if c["name"] == "resume_version_id"
    )["nullable"]
    with engine.connect() as connection:
        assert (
            connection.execute(
                text("SELECT resume_version_id FROM assessment_sessions WHERE id='s'")
            ).scalar_one()
            == "v"
        )
    engine.dispose()
