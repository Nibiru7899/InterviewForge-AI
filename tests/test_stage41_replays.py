"""Controlled synthetic API replays. Fake scores exercise workflow, not model accuracy."""

import json
from dataclasses import replace
from pathlib import Path

import pytest
from app.agents.contracts import ReportOutput, ReportSection
from app.agents.deepseek import AgentRole, InvocationResult
from app.infrastructure.crypto import decrypt_text
from app.infrastructure.database import SessionLocal
from app.infrastructure.models import CompetencyEvidence, InterviewTurn, SessionCompetencyState
from sqlalchemy import select

from tests.conftest import auth_header
from tests.test_objectives_revision import confirmed_resume
from tests.test_phase2_operations import OperationalAgents

ROOT = Path("docs/verification/stage4-1/replays")


class ReplayAgents(OperationalAgents):
    fail_interviewer = False

    def invoke(self, role, system_prompt, user_prompt, output_type, strict_schema):
        if role == AgentRole.INTERVIEWER and self.fail_interviewer:
            return InvocationResult(None, "synthetic-provider", "fallback", "synthetic_outage", 0)
        if role == AgentRole.REPORT:
            facts = json.loads(user_prompt)
            output = ReportOutput(
                sections=[
                    ReportSection(
                        competency_id=c["competency_id"],
                        classification=c["status"],
                        explanation=c["next_practice"],
                        evidence_indices=[0] if c["evidence_summary"] else [],
                    )
                    for c in facts["competencies"]
                ]
            )
            return InvocationResult(output, "synthetic-report", "success", None, 0)
        # Discard fake token counts: these are not provider measurements.
        result = super().invoke(role, system_prompt, user_prompt, output_type, strict_schema)
        return replace(result, prompt_tokens=None, completion_tokens=None)


@pytest.mark.parametrize("role", ["ai-ml-engineer", "backend-engineer", "devops-sre-engineer"])
def test_controlled_interview_replay(client, monkeypatch, role):
    headers = auth_header(client)
    agents = ReplayAgents()
    agents.score = 0.4
    for module in ["profiles", "interviews", "reports"]:
        monkeypatch.setattr(f"app.application.{module}.get_agent_adapter", lambda: agents)
    client.put("/api/consent", headers=headers, json={"hosted_processing": True})
    payload = {"role_id": role}
    if role == "backend-engineer":
        resume_id = confirmed_resume(client, headers)
        project = client.get(f"/api/resumes/{resume_id}/projects", headers=headers).json()[0]
        assert (
            client.post(
                f"/api/resumes/{resume_id}/projects/{project['id']}/confirm", headers=headers
            ).status_code
            == 200
        )
        payload.update(resume_id=resume_id, project_id=project["id"], mode="combined_adaptive")
    if role == "devops-sre-engineer":
        jd = "Required: Linux permissions; Docker; service objectives; TLS. Preferred: Terraform."
        preview = client.post(
            "/api/job-targeting/preview", headers=headers, json={"role_id": role, "text": jd}
        ).json()
        payload.update(job_description=jd, job_target_digest=preview["digest"])
    response = client.post("/api/sessions", headers=headers, json=payload)
    assert response.status_code == 201, response.text
    sid = response.json()["id"]
    base = f"/api/sessions/{sid}"
    live = client.post(base + "/start", headers=headers).json()
    first = {
        "ai-ml-engineer": (
            "The training-validation gap may indicate poor generalization; I would inspect "
            "the split before adding capacity. I also used LoRA in training with frozen base "
            "weights and trainable adapter parameters."
        ),
        "backend-engineer": (
            "In Atlas I would try an index on customer, but I have not inspected the query plan "
            "or checked whether sorting still happens separately. I have not measured write cost."
        ),
        "devops-sre-engineer": (
            "I would restart the process immediately every time it exits. I have not checked "
            "its exit status or whether repeated restarts amplify a dependency failure."
        ),
    }[role]
    answers = [
        first,
        "I have not tested the failure case and cannot justify a reliable outcome yet.",
    ]
    transcript = []
    for i, answer in enumerate(answers):
        assert "mastery" not in json.dumps(live) and "rubric" not in json.dumps(live)
        transcript.append(
            {
                "question": live["turn"]["question"],
                "answer": answer,
                "source": live["generation_state"],
            }
        )
        if i == 1:
            agents.fail_interviewer = True
        result = client.post(
            base + "/answers",
            headers=headers,
            json={"answer": answer, "idempotency_key": f"replay-{i}"},
        )
        assert result.status_code == 200, result.text
        live = result.json()
        if i == 0 and role == "ai-ml-engineer":
            with SessionLocal() as db:
                skill = db.scalar(
                    select(SessionCompetencyState).where(
                        SessionCompetencyState.session_id == sid,
                        SessionCompetencyState.competency_id == "ml.llm-systems",
                    )
                )
                assert skill.mastery == 0.5
    assert live["generation_state"] == "standard_fallback"
    transcript.append(
        {
            "question": live["turn"]["question"],
            "source": live["generation_state"],
            "reason": "injected synthetic provider outage",
        }
    )
    assert client.post(base + "/finish", headers=headers).status_code == 200
    report = client.get(base + "/report", headers=headers).json()
    if role == "ai-ml-engineer":
        anchors = [a for q in report["question_audit"] for a in q.get("candidate_context", [])]
        assert any(
            a["topic_id"] == "ml.llm-systems.adaptation" and a["source_valid"] for a in anchors
        )
    with SessionLocal() as db:
        for e in db.scalars(
            select(CompetencyEvidence).join(InterviewTurn).where(InterviewTurn.session_id == sid)
        ):
            answer = decrypt_text(db.get(InterviewTurn, e.turn_id).encrypted_answer)
            assert answer[e.start_offset : e.end_offset] == decrypt_text(e.encrypted_quote)
    ROOT.mkdir(parents=True, exist_ok=True)
    (ROOT / f"{role}.json").write_text(
        json.dumps(
            {
                "kind": "fake API replay; fixture scores do not measure model accuracy",
                "role": role,
                "configuration": payload,
                "transcript": transcript,
                "report": report,
            },
            indent=2,
        )
        + "\n"
    )


def test_explicit_contradiction_correction_replay(client, monkeypatch):
    from tests.test_checkpoint6 import (
        test_conflict_requires_explicit_grounded_resolution_and_keeps_history as replay,
    )

    real_get = client.get

    def capture(url, **kwargs):
        if url != "/api/privacy/export":
            return real_get(url, **kwargs)
        headers = kwargs["headers"]
        sessions = real_get("/api/sessions", headers=headers).json()
        reports = []
        for session in sessions:
            sid = session["id"]
            assert client.post(f"/api/sessions/{sid}/finish", headers=headers).status_code == 200
            reports.append(real_get(f"/api/sessions/{sid}/report", headers=headers).json())
        response = real_get(url, **kwargs)
        data = response.json()
        assert data["contradictions"][0]["status"] == "RESOLVED"
        ROOT.mkdir(parents=True, exist_ok=True)
        (ROOT / "contradiction-correction.json").write_text(
            json.dumps(
                {
                    "kind": "fake ScriptedAgents replay; explicit refs, not hosted semantics",
                    "reports": reports,
                    "synthetic_export": data,
                },
                indent=2,
            )
            + "\n"
        )
        return response

    monkeypatch.setattr(client, "get", capture)
    replay(client, monkeypatch)
