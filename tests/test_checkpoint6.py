"""Regressions from the candidate audit; no provider calls or owner database."""

import pytest
from app.application.job_targeting import map_job_description
from app.application.reports import _classification, _competency_fact
from app.assessment.objectives import familiarity_for, repeats
from app.infrastructure.crypto import encrypt_text
from app.infrastructure.models import CompetencyEvidence, ResumeSpan, SessionCompetencyState
from app.roles.catalog import get_role
from app.roles.topics import topics_for


def state(**updates):
    values = dict(
        competency_id="ml.fundamentals",
        mastery=0.755,
        uncertainty=0.25,
        evidence_count=2,
        independent_evidence_count=2,
        contradiction_count=0,
        role_importance=1.0,
    )
    values.update(updates)
    return SessionCompetencyState(**values)


def evidence(score, family):
    return CompetencyEvidence(
        score=score,
        reliability=1.0,
        novelty_family=family,
        encrypted_quote=encrypt_text("Synthetic exact evidence"),
    )


def test_perfect_answers_below_conservative_target_are_not_a_verified_gap():
    rows = [evidence(1.0, "mechanism"), evidence(1.0, "decision")]
    fact = _competency_fact(
        state(),
        name="Fundamentals",
        target=0.85,
        minimum_evidence=2,
        project_mode=False,
        evidence=rows,
        signals={"gaps": [], "misconceptions": []},
    )
    # Perfect answers from two distinct families are strong evidence, never a gap, even
    # though the slow-moving mastery estimate has not yet reached the target.
    assert fact["status"] == "strong_evidence"
    assert fact["reliable_gap"] is None
    assert fact["observed_score"] == 1.0
    assert fact["mastery"] == 0.755  # interpretation only; no arithmetic change


def test_two_independent_partial_answers_support_a_gap_but_one_does_not():
    rows = [evidence(0.25, "mechanism"), evidence(0.35, "decision")]
    assert (
        _classification(
            state(mastery=0.4),
            aggregate_evidence=rows,
            detected_gaps=["Cannot explain split isolation"],
        )
        == "improvement_needed"
    )
    assert (
        _classification(state(independent_evidence_count=1), aggregate_evidence=rows[:1])
        == "insufficient_evidence"
    )
    rows[1].novelty_family = "mechanism"
    assert _classification(state(), aggregate_evidence=rows) == "insufficient_evidence"


def test_report_distinguishes_unasked_unavailable_and_valid_evidence():
    def fact(answered, asked, rows):
        return _competency_fact(
            state(evidence_count=len(rows), independent_evidence_count=len(rows)),
            name="Fundamentals",
            target=0.85,
            minimum_evidence=2,
            project_mode=False,
            evidence=rows,
            signals={"gaps": [], "misconceptions": []},
            answered_count=answered,
            asked_count=asked,
        )

    assert fact(0, 0, [])["evaluation_state"] == "NOT_ASKED"
    unavailable = fact(1, 1, [])
    assert unavailable["status"] == "answered_evaluation_unavailable"
    assert "You answered" in unavailable["assessment_basis"]
    assert unavailable["evidence_score"] is None
    assert fact(1, 1, [evidence(0.9, "mechanism")])["evaluation_state"] == "ASSESSED"


def test_boilerplate_does_not_block_different_role_topics():
    assert not repeats(
        "How does container images work in a realistic implementation during normal operation?",
        "How does database indexes work in a realistic implementation during normal operation?",
    )
    assert repeats("Explain how database indexes work?", "Explain how database indexes work?")


def test_familiarity_is_local_and_negated_or_limited_exposure_is_neutral():
    for text, expected in (
        ("No production deployment claims", "NEGATED"),
        ("I have not used deployment", "NEGATED"),
        ("I am learning deployment", "LIMITED_EXPOSURE"),
        ("I deployed a service; I used deployment scripts", "POSITIVE_MENTION"),
    ):
        span = ResumeSpan(id="span", start_offset=0, end_offset=len(text))
        result = familiarity_for(topics_for("ml.production"), [span], text)[
            "ml.production.inference"
        ]
        assert result["mention_status"] == expected
        assert result["mentioned_in_resume"] == (expected == "POSITIVE_MENTION")


def test_mixed_line_job_requirements_preserve_priority_and_unmapped_fragments():
    mapped = map_job_description(
        "Required: Python, model evaluation; Preferred: LLMs, geospatial annotation",
        get_role("ai-ml-engineer"),
    )
    assert "ml.evaluation.metrics" in mapped["required_topic_ids"]
    assert "ml.llm-systems.adaptation" in mapped["preferred_topic_ids"]
    assert "geospatial annotation" in mapped["limitations"]


def test_old_contradiction_does_not_repeatedly_inflate_uncertainty():
    from app.assessment.skill_state import SkillState

    skill = SkillState("backend.api-design", 1.0)
    skill.apply_evidence(0.95, 1.0, "mechanism")
    skill.apply_evidence(0.20, 1.0, "decision")
    previous = skill.uncertainty
    skill.apply_evidence(0.25, 1.0, "diagnosis")
    assert skill.uncertainty == previous * 0.5
    assert skill.contradiction_count == 1


@pytest.mark.parametrize(
    "roles",
    [
        ("backend-engineer", "devops-sre-engineer", "ai-ml-engineer"),
        ("ai-ml-engineer", "backend-engineer", "devops-sre-engineer"),
    ],
)
def test_same_candidate_can_complete_three_roles_without_shell_collisions(client, roles):
    from tests.conftest import auth_header
    from tests.test_objectives_revision import confirmed_resume

    headers = auth_header(client)
    resume_id = confirmed_resume(client, headers)
    for role in roles:
        created = client.post(
            "/api/sessions",
            headers=headers,
            json={
                "resume_id": resume_id,
                "mode": "adaptive_role",
                "role_id": role,
            },
        )
        assert created.status_code == 201
        url = f"/api/sessions/{created.json()['id']}"
        live = client.post(url + "/start", headers=headers).json()
        assert live["turn"] and live["status"] == "active", (role, live)
        for index in range(12):
            live = client.post(
                url + "/answers",
                headers=headers,
                json={
                    "answer": "I would inspect a concrete example; evaluation is offline.",
                    "idempotency_key": f"{role}-answer-{index}",
                },
            ).json()
            if live["status"] == "completed":
                break
        assert live["status"] == "completed"
        assert index >= 3


def test_all_active_role_topic_fallbacks_test_each_evidence_objective():
    from app.application.interviews import _objective_question
    from app.assessment.objectives import METHODS, Objective, validate_objective
    from app.assessment.questions import get_questions

    for role_id in ("backend-engineer", "devops-sre-engineer", "ai-ml-engineer"):
        for competency in get_role(role_id).competencies:
            reference = next(
                q for q in get_questions(role_id) if q.primary_competency_id == competency.id
            )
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
                    assert not validate_objective(question.template, objective, None), (
                        question.template
                    )
                    assert "realistic implementation" not in question.template


def test_explicit_contribution_is_grounded_and_not_invented(client):
    from tests.conftest import auth_header
    from tests.test_objectives_revision import confirmed_resume

    headers = auth_header(client)
    resume_id = confirmed_resume(client, headers)
    # Re-confirmation uses an immutable new version, not an edit of old evidence.
    text = (
        "Projects\nSpeech Bridge | Whisper, LoRA\nFine-tuned Whisper using LoRA.\n"
        "Evaluated transcription errors on held-out clips."
    )
    response = client.post(
        f"/api/resumes/{resume_id}/confirm", headers=headers, json={"corrected_redacted_text": text}
    )
    assert response.status_code == 200
    projects = client.get(f"/api/resumes/{resume_id}/projects", headers=headers).json()
    assert any(
        "Fine-tuned Whisper using LoRA" in p["contribution"] and "LoRA" in p["technologies"]
        for p in projects
    )
    assert all(not p["is_confirmed"] for p in projects)


def test_conflict_requires_explicit_grounded_resolution_and_keeps_history(client, monkeypatch):
    import json
    from dataclasses import replace

    from app.agents.contracts import ConflictResolution
    from app.agents.deepseek import AgentRole
    from app.infrastructure.database import SessionLocal
    from app.infrastructure.models import EvidenceContradiction
    from sqlalchemy import select

    from tests.conftest import auth_header
    from tests.test_objectives_revision import ScriptedAgents, confirmed_resume, role_session

    class Agents(ScriptedAgents):
        resolve = False

        def invoke(self, role, system_prompt, user_prompt, output_type, strict_schema):
            result = super().invoke(role, system_prompt, user_prompt, output_type, strict_schema)
            if role == AgentRole.EVALUATOR and self.resolve:
                conflicts = json.loads(
                    user_prompt.split("Open conflicts: ", 1)[1].split("\nValidation feedback:", 1)[
                        0
                    ]
                )
                answer = user_prompt.split("\nAnswer: ", 1)[1]
                result = replace(
                    result,
                    payload=result.payload.model_copy(
                        update={
                            "conflict_resolutions": [
                                ConflictResolution(
                                    conflict_id=item["conflict_id"],
                                    reconciled=True,
                                    start_offset=0,
                                    end_offset=len(answer),
                                    quote=answer,
                                )
                                for item in conflicts
                            ]
                        }
                    ),
                )
            return result

    headers = auth_header(client)
    resume_id = confirmed_resume(client, headers)
    agents = Agents(0.95)
    monkeypatch.setattr("app.application.interviews.get_agent_adapter", lambda: agents)
    client.put("/api/consent", headers=headers, json={"hosted_processing": True})
    sid = role_session(client, headers, resume_id)
    url = f"/api/sessions/{sid}"
    client.post(url + "/start", headers=headers)

    def answer(text, key):
        response = client.post(
            url + "/answers", headers=headers, json={"answer": text, "idempotency_key": key}
        )
        assert response.status_code == 200
        return response.json()

    answer("The server validates ownership before making a request change.", "first-claim")
    agents.score = 0.2
    agents.contradictions = ["Earlier ownership validation conflicts with trusting the client."]
    live = answer(
        "Actually I trusted the client owner field and performed no server ownership check.",
        "conflicting-claim",
    )
    assert "earlier" in live["turn"]["question"].lower()
    assert "later" in live["turn"]["question"].lower()
    with SessionLocal() as db:
        conflict = db.scalar(
            select(EvidenceContradiction).where(EvidenceContradiction.session_id == sid)
        )
        conflict_id = conflict.id
        assert conflict.status == "OPEN"
        assert "client" not in conflict.encrypted_conflict_summary
    agents.score = 0.95
    agents.contradictions = []
    answer(
        "I understand the mechanism well and can explain a technically strong example.",
        "evasive-resolution",
    )
    with SessionLocal() as db:
        assert db.get(EvidenceContradiction, conflict_id).status == "UNRESOLVED"
    # A later diagnostic is needed; a high score did not resolve this conflict.
    agents.resolve = True
    answer(
        "My earlier claim was inaccurate: I trusted client ownership. "
        "The correction is a server-side owner check, verified using cross-user denial tests.",
        "explicit-resolution",
    )
    with SessionLocal() as db:
        conflict = db.get(EvidenceContradiction, conflict_id)
        assert (
            conflict.status == "RESOLVED"
            and conflict.resolution_evidence_id
            and conflict.resolved_at
        )
    exported = client.get("/api/privacy/export", headers=headers).json()
    assert exported["contradictions"][0]["status"] == "RESOLVED"
    assert (
        client.request(
            "DELETE",
            "/api/privacy/account",
            headers=headers,
            json={"password": "secure-password-123"},
        ).status_code
        == 204
    )


def test_evaluator_evidence_rejection_gets_one_corrective_retry(client, monkeypatch):
    from dataclasses import replace

    from app.agents.deepseek import AgentRole
    from app.infrastructure.database import SessionLocal
    from app.infrastructure.models import AgentCall
    from sqlalchemy import select

    from tests.conftest import auth_header
    from tests.test_objectives_revision import ScriptedAgents, confirmed_resume, role_session

    class RepairAgents(ScriptedAgents):
        evaluations = 0

        def invoke(self, role, system_prompt, user_prompt, output_type, strict_schema):
            result = super().invoke(role, system_prompt, user_prompt, output_type, strict_schema)
            if role == AgentRole.EVALUATOR:
                self.evaluations += 1
                if self.evaluations == 1:
                    criteria = result.payload.criteria
                    result = replace(
                        result,
                        payload=result.payload.model_copy(
                            update={"criteria": criteria + [criteria[0]]}
                        ),
                    )
                else:
                    assert "Previous output failed evidence validation" in user_prompt
            return replace(result, request_count=1)

    headers = auth_header(client)
    resume_id = confirmed_resume(client, headers)
    agents = RepairAgents(0.95)
    monkeypatch.setattr("app.application.interviews.get_agent_adapter", lambda: agents)
    client.put("/api/consent", headers=headers, json={"hosted_processing": True})
    sid = role_session(client, headers, resume_id)
    client.post(f"/api/sessions/{sid}/start", headers=headers)
    response = client.post(
        f"/api/sessions/{sid}/answers",
        headers=headers,
        json={
            "answer": "I validate the API contract at the boundary and test compatible responses.",
            "idempotency_key": "repair-one",
        },
    )
    assert response.status_code == 200 and agents.evaluations == 2
    with SessionLocal() as db:
        calls = list(
            db.scalars(
                select(AgentCall).where(
                    AgentCall.session_id == sid, AgentCall.agent_role == "evaluator"
                )
            )
        )
        assert len(calls) == 2
        assert sum(call.application_accepted for call in calls) == 1
        assert any(call.failure_code == "evidence_validation_rejected" for call in calls)


def test_async_agent_calls_are_linked_to_the_operation(client, monkeypatch):
    from app.infrastructure.database import SessionLocal
    from app.infrastructure.models import AgentCall
    from sqlalchemy import select

    from tests.test_phase2_operations import setup, wait_ready

    headers, _, _, resume_id, _ = setup(client, monkeypatch)
    created = client.post(
        "/api/sessions",
        headers=headers,
        json={"resume_id": resume_id, "role_id": "backend-engineer"},
    ).json()
    operation = client.post(
        f"/api/sessions/{created['id']}/operations",
        headers=headers,
        json={"kind": "start", "idempotency_key": "linked-start"},
    ).json()
    wait_ready(client, headers, created["id"], operation)
    with SessionLocal() as db:
        calls = list(db.scalars(select(AgentCall).where(AgentCall.session_id == created["id"])))
        assert calls and all(call.operation_id == operation["id"] for call in calls)
