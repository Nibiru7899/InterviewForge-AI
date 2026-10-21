"""Real application paths with synthetic accounts and fake assigned criterion scores."""

import json
from pathlib import Path
from time import perf_counter

import pytest
from app.application.learning_execution import process_pending
from app.config import get_settings
from app.infrastructure.database import SessionLocal
from app.infrastructure.models import InterviewTurn
from app.learning.optimization import compare
from app.learning.schemas import Knowledge
from sqlalchemy import select

from tests.conftest import auth_header
from tests.test_objectives_revision import confirmed_resume
from tests.test_phase2_operations import OperationalAgents

INITIAL = [
    "I would partition the samples by collection time and reserve a later validation cohort.",
    "The split unit should keep all visits from a given patient together to expose leakage.",
    "A preprocessing object is fitted inside each training fold "
    "and applied unchanged to validation.",
    "The decision threshold follows the permitted review workload "
    "and the cost of a false negative.",
]
DIAGNOSTIC = [
    "The calibration dimensions align from the right; "
    "I would trace the batch axes and resulting shape.",
    "A slice may share parent storage. I would isolate a writable copy "
    "and check the untouched input.",
    "Allocation lifetime and the memory ceiling decide whether "
    "the transformation can run out of place.",
    "Sentinel inputs and allocation measurements expose hidden copies and unintended mutation.",
]
REASSESSMENT = [
    "Broadcasting compares trailing dimensions, so the additional sensor axis "
    "creates a larger result.",
    "A writable view aliases its original buffer; an independent allocation "
    "prevents mutation of it.",
    "The explicit copy costs memory while avoiding shared writes "
    "across subsequent batch operations.",
    "I would assert the expected output shape and compare preserved input snapshots "
    "after transformation.",
]


def complete(client, headers, sid, answers, key):
    response = client.post(f"/api/sessions/{sid}/start", headers=headers)
    assert response.status_code == 200, response.text
    questions = []
    for index, answer in enumerate(answers):
        live = client.get(f"/api/sessions/{sid}/live", headers=headers).json()
        if live["status"] == "completed":
            break
        questions.append(live["turn"]["question"])
        response = client.post(
            f"/api/sessions/{sid}/answers",
            headers=headers,
            json={
                "answer": answer,
                "idempotency_key": f"{key}-{index}",
            },
        )
        assert response.status_code == 200, response.text
    live = client.get(f"/api/sessions/{sid}/live", headers=headers).json()
    if live["status"] != "completed":
        response = client.post(f"/api/sessions/{sid}/finish", headers=headers)
        assert response.status_code == 200, response.text
    report = client.get(f"/api/sessions/{sid}/report", headers=headers)
    assert report.status_code == 200, report.text
    return report.json(), questions


@pytest.mark.parametrize("arm", ["incumbent", "criterion", "uncertainty_shadow", "combined"])
def test_full_resume_jd_to_independent_reassessment_and_replan(client, monkeypatch, arm):
    started = perf_counter()
    monkeypatch.setenv(
        "INTERVIEWFORGE_CRITERION_TARGETED_FOLLOWUPS", str(arm in {"criterion", "combined"}).lower()
    )
    monkeypatch.setenv(
        "INTERVIEWFORGE_ASSESSMENT_SHADOW_MODE",
        "shadow" if arm in {"uncertainty_shadow", "combined"} else "off",
    )
    get_settings.cache_clear()
    fake = OperationalAgents()
    fake.score = 0.2
    for module in ("profiles", "interviews", "reports"):
        monkeypatch.setattr(f"app.application.{module}.get_agent_adapter", lambda: fake)
    headers = auth_header(client)
    client.put("/api/consent", headers=headers, json={"hosted_processing": True})
    rid = confirmed_resume(client, headers)
    created = client.post(
        "/api/sessions",
        headers=headers,
        json={
            "role_id": "ai-ml-engineer",
            "resume_id": rid,
            "job_description": "Required Python and NumPy. Preferred model validation.",
            "job_targeting_confirmed": True,
        },
    )
    assert created.status_code == 201, created.text
    sid = created.json()["id"]
    original_report, original_questions = complete(client, headers, sid, INITIAL, "initial")
    response = client.post(
        "/api/learning/plans",
        headers=headers,
        json={
            "role_id": "ai-ml-engineer",
            "assessment_id": sid,
            "weekly_minutes": 180,
            "idempotency_key": "real-evidence-plan",
        },
    )
    assert response.status_code == 200, response.text
    original_plan = response.json()
    response = client.post(
        f"/api/learning/plans/{original_plan['id']}/activate",
        headers=headers,
        json={"idempotency_key": "activate"},
    )
    assert response.status_code == 200, response.text
    view = response.json()
    # If original evidence is sparse, the real plan supplies a targeted diagnostic first.
    for index in range(3):
        remediation = next(
            (t for t in view["tasks"] if t["action"]["kind"] == "remediation" and t["eligible"]),
            None,
        )
        if remediation:
            break
        task = next(
            t for t in view["tasks"] if t["action"]["kind"] == "diagnostic" and t["eligible"]
        )
        response = client.post(
            f"/api/learning/tasks/{task['id']}/assessments",
            headers=headers,
            json={"idempotency_key": f"diagnostic-{index}", "expected_revision": task["revision"]},
        )
        assert response.status_code == 200, response.text
        view = response.json()
        focused_sid = next(t["session_id"] for t in view["tasks"] if t["id"] == task["id"])
        complete(client, headers, focused_sid, DIAGNOSTIC, f"diagnostic-{index}")
        process_pending()
        view = client.get(f"/api/learning/journeys/{view['id']}", headers=headers).json()
    remediation = next(
        t for t in view["tasks"] if t["action"]["kind"] == "remediation" and t["eligible"]
    )
    topic = remediation["action"]["topic_id"]
    for kind in ("remediation", "exercise"):
        task = next(
            t
            for t in view["tasks"]
            if t["action"]["topic_id"] == topic and t["action"]["kind"] == kind
        )
        response = client.post(
            f"/api/learning/tasks/{task['id']}/activity",
            headers=headers,
            json={
                "kind": "completed",
                "idempotency_key": f"complete-{kind}",
                "expected_revision": task["revision"],
            },
        )
        assert response.status_code == 200, response.text
        view = response.json()
    task = next(
        t
        for t in view["tasks"]
        if t["action"]["topic_id"] == topic and t["action"]["kind"] == "planned_reassessment"
    )
    before_replan = view["plan"]["id"]
    response = client.post(
        f"/api/learning/tasks/{task['id']}/assessments",
        headers=headers,
        json={
            "idempotency_key": "independent-reassessment",
            "expected_revision": task["revision"],
        },
    )
    assert response.status_code == 200, response.text
    view = response.json()
    reassessment_sid = next(t["session_id"] for t in view["tasks"] if t["id"] == task["id"])
    fake.score = 1.0  # Assigned fault-control outcome; not observed educational improvement.
    reassessment_report, reassessment_questions = complete(
        client, headers, reassessment_sid, REASSESSMENT, "reassessment"
    )
    process_pending()
    final = client.get(f"/api/learning/journeys/{view['id']}", headers=headers).json()
    assert final["plan"]["id"] != before_replan
    assert (
        client.get(f"/api/learning/plans/{original_plan['id']}", headers=headers).json()
        == original_plan
    )
    assert client.get(f"/api/sessions/{sid}/report", headers=headers).json() == original_report
    comparisons = compare(
        "ai-ml-engineer",
        [Knowledge.model_validate(k) for k in final["plan"]["knowledge"]],
        180,
        available_minutes=final["remaining_minutes"],
    )
    assert comparisons.metrics["experimental_feasible"]
    with SessionLocal() as db:
        turns = list(
            db.scalars(
                select(InterviewTurn).where(InterviewTurn.session_id.in_([sid, reassessment_sid]))
            )
        )
        accepted = sum(
            bool(t.follow_up_signals.get("criterion_provenance", {}).get("structural_acceptance"))
            for t in turns
        )
        shadow = [
            t.follow_up_signals["assessment_shadow"]
            for t in turns
            if "assessment_shadow" in t.follow_up_signals
        ]
        assert all(s["semantic_status"] == "unverified" for s in shadow)
    output = Path("docs/verification/math-upgrade-final") / f"workflow-{arm}.json"
    output.write_text(
        json.dumps(
            {
                "arm": arm,
                "provenance": (
                    "Synthetic accounts and assigned fake scores, "
                    "not semantic or learning-quality evidence"
                ),
                "questions": original_questions,
                "reassessment_questions": reassessment_questions,
                "agent_roles_called": [role.value for role in fake.calls],
                "agent_calls": len(fake.calls),
                "accepted_evaluations": accepted,
                "shadow_assessments": shadow,
                "optimizer_shadow": comparisons.metrics,
                "replanned": True,
                "history_preserved": True,
                "elapsed_seconds": perf_counter() - started,
                "original_report": original_report,
                "reassessment_report": reassessment_report,
                "hosted_requests": 0,
            },
            indent=2,
        ),
        encoding="utf-8",
    )
