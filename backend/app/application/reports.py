import json

from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.agents.contracts import ReportOutput
from app.agents.openrouter import AgentRole
from app.agents.provider import get_agent_adapter
from app.agents.services import write_report
from app.assessment.project_dimensions import PROJECT_DIMENSIONS
from app.infrastructure.crypto import decrypt_text, encrypt_text
from app.infrastructure.models import (
    AgentCall,
    AssessmentReport,
    AssessmentSession,
    CompetencyEvidence,
    Consent,
    InterviewTurn,
    ResumeProject,
    SessionCompetencyState,
    SkillMemory,
    User,
)
from app.orchestration.workflow import trace_workflow
from app.resumes.projects import project_payload
from app.roles.catalog import get_role


def _classification(
    state: SessionCompetencyState,
    target: float = 0.70,
    minimum_evidence: int = 2,
    project_mode: bool = False,
) -> str:
    if state.evidence_count == 0:
        return "not_assessed"
    if state.independent_evidence_count < minimum_evidence or state.uncertainty > 0.40:
        return "insufficient_evidence"
    if state.contradiction_count:
        return "unresolved_contradiction"
    if state.mastery >= target:
        return "demonstrated_strength" if project_mode else "strong_evidence"
    return "improvement_needed"


def _facts(db: Session, session: AssessmentSession) -> dict[str, object]:
    role = get_role(session.role_id) if session.role_id else None
    definitions = list(role.competencies) if role else list(PROJECT_DIMENSIONS)
    names = {item.id: item.name for item in definitions}
    targets = {item.id: getattr(item, "target_mastery", 0.70) for item in definitions}
    minimum_evidence = {
        item.id: getattr(item, "minimum_independent_evidence", 2) for item in definitions
    }
    project_mode = session.mode == "project_deep_dive"
    states = list(
        db.scalars(
            select(SessionCompetencyState)
            .where(SessionCompetencyState.session_id == session.id)
            .order_by(SessionCompetencyState.role_importance.desc())
        )
    )
    evidence = list(
        db.scalars(
            select(CompetencyEvidence).where(
                CompetencyEvidence.session_id == session.id,
                CompetencyEvidence.criterion_id == "aggregate",
            )
        )
    )
    evidence_by_competency: dict[str, list[str]] = {}
    for item in evidence:
        evidence_by_competency.setdefault(item.competency_id, []).append(
            decrypt_text(item.encrypted_quote)
        )
    competencies = [
        {
            "competency_id": state.competency_id,
            "name": names.get(state.competency_id, state.competency_id),
            "status": _classification(
                state,
                targets.get(state.competency_id, 0.70),
                minimum_evidence.get(state.competency_id, 2),
                project_mode,
            ),
            "mastery": round(state.mastery, 3),
            "target_mastery": (
                None if project_mode else round(targets.get(state.competency_id, 0.70), 3)
            ),
            "confidence": round(1.0 - state.uncertainty, 3),
            "reliable_gap": (
                None
                if project_mode
                or state.independent_evidence_count < minimum_evidence.get(state.competency_id, 2)
                or state.uncertainty > 0.40
                else round(
                    state.role_importance
                    * max(0.0, targets.get(state.competency_id, 0.70) - state.mastery)
                    * (1.0 - state.uncertainty),
                    3,
                )
            ),
            "evidence_count": state.evidence_count,
            "independent_evidence_count": state.independent_evidence_count,
            "contradiction_count": state.contradiction_count,
            "evidence_summary": evidence_by_competency.get(state.competency_id, [])[:2],
            "misconceptions": (
                ["Conflicting evidence should be revisited in a future practice session."]
                if state.contradiction_count
                else []
            ),
            "next_practice": _next_practice(
                _classification(
                    state,
                    targets.get(state.competency_id, 0.70),
                    minimum_evidence.get(state.competency_id, 2),
                    project_mode,
                ),
                names.get(state.competency_id, state.competency_id),
            ),
        }
        for state in states
    ]
    turns = list(db.scalars(select(InterviewTurn).where(InterviewTurn.session_id == session.id)))
    signals: dict[str, dict[str, list[str]]] = {}
    for turn in turns:
        signal_bucket = signals.setdefault(
            turn.primary_competency_id,
            {"gaps": [], "misconceptions": [], "contradictions": []},
        )
        values = turn.follow_up_signals or {}
        for source_key, target_key in (
            ("detected_gaps", "gaps"),
            ("possible_misconceptions", "misconceptions"),
            ("contradiction_signals", "contradictions"),
        ):
            raw = values.get(source_key, [])
            if isinstance(raw, list):
                signal_bucket[target_key].extend(str(value) for value in raw)
    skill_gaps: list[dict[str, object]] = []
    limitations: list[dict[str, str]] = []
    for competency_item in competencies:
        competency_id = str(competency_item["competency_id"])
        signal = signals.get(
            competency_id, {"gaps": [], "misconceptions": [], "contradictions": []}
        )
        if competency_item["status"] in {"not_assessed", "insufficient_evidence"}:
            limitations.append(
                {
                    "competency_id": competency_id,
                    "name": str(competency_item["name"]),
                    "reason": str(competency_item["status"]).replace("_", " "),
                }
            )
            continue
        if competency_item["status"] in {"improvement_needed", "unresolved_contradiction"}:
            state = next(value for value in states if value.competency_id == competency_id)
            kind = (
                "contradiction_to_resolve"
                if competency_item["status"] == "unresolved_contradiction"
                else "verified_gap"
            )
            target = targets.get(competency_id, 0.70)
            priority = round(
                state.role_importance
                * max(0.0, target - state.mastery)
                * (1.0 - min(state.uncertainty, 0.9)),
                3,
            )
            skill_gaps.append(
                {
                    "competency_id": competency_id,
                    "name": competency_item["name"],
                    "kind": kind,
                    "priority": priority,
                    "evidence": competency_item["evidence_summary"],
                    "detected_gaps": list(dict.fromkeys(signal["gaps"]))[:3],
                    "misconceptions": list(dict.fromkeys(signal["misconceptions"]))[:3],
                    "contradictions": list(dict.fromkeys(signal["contradictions"]))[:3],
                    "practice_objectives": [
                        (
                            f"Explain the core principles of {competency_item['name']} "
                            "without prompts."
                        ),
                        f"Apply {competency_item['name']} to a scenario and justify trade-offs.",
                        (
                            "Validate the solution and name a failure mode for "
                            f"{competency_item['name']}."
                        ),
                    ],
                    "readiness_criteria": (
                        "Provide two independent, concrete examples with trade-offs and validation."
                    ),
                    "project_specific": session.mode == "project_deep_dive",
                }
            )
    skill_gaps.sort(
        key=lambda value: value["priority"] if isinstance(value["priority"], float) else 0.0,
        reverse=True,
    )
    roadmap: list[dict[str, object]] = []
    for index, gap in enumerate(skill_gaps[:7]):
        objectives = gap.get("practice_objectives")
        objective = objectives[index % 3] if isinstance(objectives, list) else "Review the gap."
        roadmap.append({"day": index + 1, "focus": gap["name"], "objective": objective})
    project = (
        db.get(ResumeProject, session.selected_project_id) if session.selected_project_id else None
    )
    return {
        "session_id": session.id,
        "role_id": session.role_id,
        "role_name": role.name if role else None,
        "display_title": (
            role.name
            if role
            else str(project_payload(project)["name"])
            if project is not None
            else "Project Deep Dive"
        ),
        "mode": session.mode,
        "project": project_payload(project) if project is not None else None,
        "skill_gaps": skill_gaps,
        "coverage_limitations": limitations,
        "practice_roadmap": roadmap,
        "stopping_reason": session.stopping_reason,
        "competencies": competencies,
    }


def _next_practice(status: str, name: str) -> str:
    if status == "strong_evidence":
        return f"Practice a harder {name} scenario and explain deeper trade-offs."
    if status == "improvement_needed":
        return (
            f"Review {name} fundamentals, then answer one applied scenario with verification steps."
        )
    return f"Collect two independent examples that demonstrate {name}."


def _fallback_narrative(facts: dict[str, object]) -> str:
    competencies = facts["competencies"]
    assert isinstance(competencies, list)
    strong = [
        item["name"]
        for item in competencies
        if item["status"] in {"strong_evidence", "demonstrated_strength"}
    ]
    improve = [item["name"] for item in competencies if item["status"] == "improvement_needed"]
    limited = [
        item["name"]
        for item in competencies
        if item["status"] in {"insufficient_evidence", "not_assessed"}
    ]
    sections = [f"Assessment completed for {facts['display_title']}."]
    sections.append(
        "Strong evidence: "
        + (", ".join(strong) if strong else "No competency met the evidence threshold yet.")
    )
    sections.append(
        "Improvement focus: "
        + (", ".join(improve) if improve else "No well-supported gap was identified.")
    )
    if limited:
        sections.append("More evidence is needed for: " + ", ".join(limited) + ".")
    sections.append("Use the competency details below to choose the next practice session.")
    return "\n\n".join(sections)


def ensure_report(db: Session, user: User, session: AssessmentSession) -> AssessmentReport:
    if session.user_id != user.id:
        raise HTTPException(status_code=404, detail="Session not found")
    if session.status != "completed":
        raise HTTPException(status_code=409, detail="Report is available after completion")
    existing = db.scalar(select(AssessmentReport).where(AssessmentReport.session_id == session.id))
    if existing is not None:
        return existing
    facts = _facts(db, session)
    trace_workflow(session.id, "report")
    narrative = _fallback_narrative(facts)
    source = "fallback"
    consent = db.scalar(select(Consent).where(Consent.user_id == user.id))
    if consent and consent.hosted_processing:
        result = write_report(get_agent_adapter(), json.dumps(facts))
        db.add(
            AgentCall(
                session_id=session.id,
                agent_role=AgentRole.REPORT.value,
                model_id=result.model_id,
                outcome=result.outcome,
                failure_code=result.failure_code,
                latency_ms=result.latency_ms,
            )
        )
        output = result.payload if isinstance(result.payload, ReportOutput) else None
        if output is not None:
            narrative, source = output.narrative, "model"
    report = AssessmentReport(
        session_id=session.id,
        facts=facts,
        encrypted_narrative=encrypt_text(narrative),
        narrative_source=source,
    )
    db.add(report)
    if consent and consent.long_term_memory and session.role_id is not None:
        _merge_memory(db, user, session, facts)
    db.flush()
    return report


def _merge_memory(
    db: Session, user: User, session: AssessmentSession, facts: dict[str, object]
) -> None:
    competencies = facts["competencies"]
    assert isinstance(competencies, list)
    for item in competencies:
        if item["status"] in {"not_assessed", "insufficient_evidence"}:
            continue
        memory = db.scalar(
            select(SkillMemory).where(
                SkillMemory.user_id == user.id,
                SkillMemory.role_id == session.role_id,
                SkillMemory.competency_id == item["competency_id"],
            )
        )
        if memory is None:
            db.add(
                SkillMemory(
                    user_id=user.id,
                    role_id=session.role_id,
                    competency_id=item["competency_id"],
                    status=item["status"],
                    mastery_summary=item["mastery"],
                )
            )
        else:
            memory.mastery_summary = 0.25 * memory.mastery_summary + 0.75 * item["mastery"]
            memory.status = item["status"]
            memory.evidence_sessions += 1


def report_payload(report: AssessmentReport) -> dict[str, object]:
    facts = dict(report.facts)
    facts.setdefault("mode", "adaptive_role")
    facts.setdefault("project", None)
    facts.setdefault("skill_gaps", [])
    facts.setdefault("coverage_limitations", [])
    facts.setdefault("practice_roadmap", [])
    return {**facts, "narrative": decrypt_text(report.encrypted_narrative)}


def progress_payload(db: Session, user: User) -> list[dict[str, object]]:
    memories = list(
        db.scalars(
            select(SkillMemory)
            .where(SkillMemory.user_id == user.id)
            .order_by(SkillMemory.updated_at.desc())
        )
    )
    return [
        {
            "role_id": item.role_id,
            "competency_id": item.competency_id,
            "status": item.status,
            "mastery_summary": round(item.mastery_summary, 3),
            "evidence_sessions": item.evidence_sessions,
            "updated_at": item.updated_at,
        }
        for item in memories
    ]
