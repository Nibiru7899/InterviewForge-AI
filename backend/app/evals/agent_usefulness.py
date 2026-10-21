"""Realistic synthetic inputs shared by offline tests and the opt-in hosted smoke."""

import json
from typing import Any

from app.agents.contracts import CandidateProfileOutput, ProfileFact
from app.agents.services import (
    evaluate_answer,
    generate_question,
    plan_interview,
    profile_resume,
    write_report,
)
from app.application.interviews import (
    _normalize_evaluation,
    _objective_question,
    _question_validation,
    _valid_evaluation,
    _validate_blueprint,
)
from app.application.profiles import grounded_profile
from app.application.reports import _validated_report_narrative
from app.assessment.objectives import Objective, validate_objective
from app.assessment.questions import get_questions
from app.evals.agent_quality import interviewer_request
from app.roles.catalog import get_role


def fixture(agent: str) -> dict[str, Any]:
    sources = {
        "s1": (
            "Atlas: I implemented FastAPI request validation and PostgreSQL transactions. "
            "Redis was considered but not used."
        ),
        "s2": (
            "Beacon: A teammate built the React dashboard. I wrote Python data checks; I did "
            "not build the dashboard."
        ),
    }
    text = "\n".join(sources.values())
    spans, offset = [], 0
    for key, value in sources.items():
        spans.append({"id": key, "start_offset": offset, "end_offset": offset + len(value)})
        offset += len(value) + 1
    role = get_role("backend-engineer")
    assert role
    ids = [c.id for c in role.competencies]
    if agent == "profile":
        return {"sources": sources, "text": text, "spans": spans}
    if agent == "planner":
        return {
            "ids": ids,
            "profile": CandidateProfileOutput(
                facts=[ProfileFact(kind="project", text=sources["s1"], span_ids=["s1"])]
            ),
            "allowed_spans": {"s1"},
        }
    if agent == "interviewer":
        ml = get_role("ai-ml-engineer")
        assert ml
        topic = next(
            t
            for c in ml.competencies
            for t in c.subtopics
            if t.id == "ml.fundamentals.generalization"
        )
        obj = Objective(
            "ml.fundamentals", topic, "diagnosis", "normal_operation", 0.55, "verify_gap", None
        )
        request = interviewer_request(obj, None, "adaptive_followup").model_copy(
            update={
                "previous_answer_excerpt": (
                    "Training accuracy is 98 percent and validation accuracy is 62 percent. I "
                    "would add more model layers."
                ),
                "previous_evidence": ["I would add more model layers."],
                "follow_up_signals": {"answer_completeness": 0.4},
            }
        )
        return {"objective": obj, "request": request}
    if agent == "evaluator":
        competency = next(c for c in role.competencies if c.id == "backend.api-design")
        topic = next(t for t in competency.subtopics if t.id.endswith(".idempotency"))
        obj = Objective(competency.id, topic, "decision", "normal_operation", 0.55, "deepen", None)
        ref = next(q for q in get_questions(role.id) if q.primary_competency_id == competency.id)
        q = _objective_question(ref, obj, None)
        answer = (
            "I give each payment a request key and keep completed responses in process memory. "
            "A repeated key returns the saved response. If the process restarts, "
            "I lose those keys. "
            "I have not handled two workers receiving the same key together."
        )
        return {"reference": q, "answer": answer}
    facts = {
        "display_title": "Synthetic Backend assessment",
        "competencies": [
            {
                "competency_id": "backend.api-design",
                "name": "API design",
                "status": "improvement_needed",
                "assessment_basis": (
                    "The answer recognizes retry keys but does not handle restart or "
                    "concurrent workers."
                ),
                "next_practice": (
                    "Explain a durable request-key lifecycle and test two concurrent submissions."
                ),
                "evidence_summary": ["If the process restarts, I lose those keys."],
            },
            {
                "competency_id": "backend.databases",
                "name": "Databases",
                "status": "strong_evidence",
                "assessment_basis": (
                    "Two independent answers explained transaction boundaries and rollback tests."
                ),
                "next_practice": (
                    "Practice a concurrent-write anomaly and justify its isolation level."
                ),
                "evidence_summary": ["I roll back both writes when the second write fails."],
            },
            {
                "competency_id": "backend.deployment",
                "name": "Deployment",
                "status": "not_assessed",
                "assessment_basis": "No deployment answer was collected.",
                "next_practice": "Collect a deployment scenario before drawing a skill conclusion.",
                "evidence_summary": [],
            },
        ],
    }
    return {"facts": facts}


def invoke(adapter: Any, agent: str, context: dict[str, Any]) -> Any:
    if agent == "profile":
        return profile_resume(adapter, context["text"], context["spans"])
    if agent == "planner":
        return plan_interview(adapter, context["ids"], context["profile"])
    if agent == "interviewer":
        return generate_question(adapter, context["request"])
    if agent == "evaluator":
        q = context["reference"]
        rubric = json.dumps(
            [{"id": c.id, "weight": c.weight, "description": c.description} for c in q.rubric]
        )
        return evaluate_answer(adapter, q.template, context["answer"], rubric)
    return write_report(adapter, json.dumps(context["facts"]))


def acceptance(agent: str, output: Any, context: dict[str, Any]) -> dict[str, Any]:
    if output is None:
        return {"accepted": False}
    if agent == "profile":
        filtered = grounded_profile(output, context["sources"])
        return {
            "accepted": bool(filtered.facts or filtered.projects),
            "validated_output": filtered.model_dump(),
            "removed_items": len(output.facts)
            + len(output.projects)
            - len(filtered.facts)
            - len(filtered.projects),
        }
    if agent == "planner":
        return {
            "accepted": _validate_blueprint(output, set(context["ids"])) is not None
            and set(output.project_probe_span_ids) <= context["allowed_spans"],
            "deterministic_order": context["ids"],
        }
    if agent == "interviewer":
        reasons = _question_validation(output.question, [], None)[1] + validate_objective(
            output.question, context["objective"], None
        )
        return {"accepted": not reasons, "reasons": reasons}
    if agent == "evaluator":
        normalized = _normalize_evaluation(output, context["reference"], context["answer"])
        return {
            "accepted": normalized is not None
            and _valid_evaluation(normalized, context["reference"], context["answer"]),
            "normalized_output": normalized.model_dump() if normalized else None,
        }
    narrative = _validated_report_narrative(output, context["facts"])
    return {"accepted": narrative is not None, "validated_narrative": narrative}
