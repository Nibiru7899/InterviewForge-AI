import json
from copy import deepcopy
from typing import cast

from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.agents.accounting import call_metadata
from app.agents.contracts import ReportOutput
from app.agents.deepseek import AgentRole
from app.agents.provider import get_agent_adapter, owned_adapter
from app.agents.services import write_report
from app.application.report_audit import question_audit, resume_claims, reviewed_targeting
from app.assessment.project_dimensions import PROJECT_DIMENSIONS
from app.infrastructure.crypto import decrypt_text, encrypt_text
from app.infrastructure.models import (
    AgentCall,
    AssessmentReport,
    AssessmentSession,
    CompetencyEvidence,
    EvidenceContradiction,
    InterviewOperation,
    InterviewTurn,
    SessionCompetencyState,
    SkillMemory,
    User,
)
from app.roles.catalog import get_role


def _clamp(value: float) -> float:
    return max(0.0, min(1.0, value))


def _observed_score(evidence: list[CompetencyEvidence]) -> float | None:
    """Return the reliability-weighted score from evaluator-backed answer evidence."""
    if not evidence:
        return None
    reliability_total = sum(item.reliability for item in evidence)
    if reliability_total <= 0:
        return None
    return sum(item.score * item.reliability for item in evidence) / reliability_total


def _score_confidence(
    state: SessionCompetencyState,
    evidence: list[CompetencyEvidence],
    minimum_evidence: int,
) -> float:
    """Estimate how much of a final area score is grounded in independent evidence."""
    if not evidence:
        return 0.0
    average_reliability = sum(item.reliability for item in evidence) / len(evidence)
    independence = min(1.0, state.independent_evidence_count / max(1, minimum_evidence))
    return _clamp(
        (1.0 - state.uncertainty) * 0.55 + average_reliability * 0.25 + independence * 0.20
    )


def _final_scoring(
    competencies: list[dict[str, object]],
    states: list[SessionCompetencyState],
    project_mode: bool,
) -> dict[str, object]:
    """Build the candidate-facing final score from validated, scoreable areas only.

    This is deliberately separate from mastery: mastery is a conservative running
    state, whereas this score summarizes reliability-weighted observed evidence at
    the end of one session. Areas with missing evidence or contradictions are
    shown as coverage limitations and cannot silently lower the numeric result.
    """
    importance = {state.competency_id: state.role_importance for state in states}
    total_weight = sum(importance.values())
    scoreable_statuses = {
        "strong_evidence",
        "demonstrated_strength",
        "meets_target",
        "improvement_needed",
        "below_target_estimate",
    }
    scoreable = [
        item
        for item in competencies
        if item["status"] in scoreable_statuses and item.get("evidence_score") is not None
    ]
    covered_weight = sum(importance.get(str(item["competency_id"]), 0.0) for item in scoreable)
    coverage = covered_weight / total_weight if total_weight else 0.0
    if not scoreable or covered_weight <= 0:
        return {
            "version": "v1",
            "label": "More evidence needed",
            "overall_score": None,
            "coverage_percent": round(coverage * 100),
            "confidence_percent": 0,
            "assessed_area_count": 0,
            "total_area_count": len(competencies),
            "is_provisional": True,
            "basis": "No area had enough validated evidence for a final numeric score.",
        }
    weighted_score = (
        sum(
            float(cast(float, item["evidence_score"]))
            * importance.get(str(item["competency_id"]), 0.0)
            for item in scoreable
        )
        / covered_weight
    )
    weighted_confidence = (
        sum(
            float(cast(float, item["score_confidence"]))
            * importance.get(str(item["competency_id"]), 0.0)
            for item in scoreable
        )
        / covered_weight
    )
    provisional = coverage < 0.60 or weighted_confidence < 0.60
    score = round(weighted_score * 100)
    label = "Evidence score in assessed areas"
    return {
        "version": "v1",
        "label": label,
        "overall_score": score,
        "coverage_percent": round(coverage * 100),
        "confidence_percent": round(weighted_confidence * 100),
        "assessed_area_count": len(scoreable),
        "total_area_count": len(competencies),
        "is_provisional": provisional,
        "basis": (
            "A reliability-weighted summary of validated answer evidence, blended with "
            "the conservative session estimate. Missing evidence and unresolved "
            "contradictions are excluded. This is not overall role readiness."
        ),
    }


def _classification(
    state: SessionCompetencyState,
    target: float = 0.70,
    minimum_evidence: int = 2,
    project_mode: bool = False,
    aggregate_evidence: list[CompetencyEvidence] | None = None,
    detected_gaps: list[str] | None = None,
    misconceptions: list[str] | None = None,
    open_conflict: bool = True,
) -> str:
    if state.evidence_count == 0:
        return "not_assessed"
    # A score jump between answers (weak, then strong) raises uncertainty but is not a
    # contradiction; only an open evidence conflict makes the area unresolved.
    if state.contradiction_count and open_conflict:
        return "unresolved_contradiction"
    if state.independent_evidence_count < minimum_evidence or state.uncertainty > 0.40:
        return "insufficient_evidence"
    if (
        aggregate_evidence is not None
        and len({item.novelty_family for item in aggregate_evidence}) < minimum_evidence
    ):
        return "insufficient_evidence"
    # Mastery moves slowly from its neutral prior, so consistently excellent answers
    # from distinct families also qualify through the observed evidence itself.
    consistently_excellent = (
        aggregate_evidence is not None
        and len({item.novelty_family for item in aggregate_evidence}) >= minimum_evidence
        and min(item.score for item in aggregate_evidence) >= 0.80
        and _observed_score(aggregate_evidence) is not None
        and (_observed_score(aggregate_evidence) or 0.0) >= 0.88
        and state.uncertainty <= 0.25
    )
    if (
        state.mastery >= max(0.80, target + 0.10) and state.uncertainty <= 0.20
    ) or consistently_excellent:
        return "demonstrated_strength" if project_mode else "strong_evidence"
    if state.mastery >= target:
        return "meets_target"
    # Slow mastery can trail strong, repeated evidence: two independent families with
    # an observed score at or above target meet it (never labelled "below target").
    observed = _observed_score(aggregate_evidence) if aggregate_evidence else None
    if observed is not None and observed >= max(target, 0.80):
        return "meets_target"
    # Prior shrinkage is not evidence of a deficiency. Require reliable partial
    # answers from distinct families before calling an area a verified gap.
    weak_families = {
        item.novelty_family
        for item in aggregate_evidence or []
        if item.reliability >= 0.65
        and item.score < target - (0.0 if detected_gaps or misconceptions else 0.10)
    }
    if len(weak_families) >= minimum_evidence:
        return "improvement_needed"
    return "below_target_estimate"


def _assessment_basis(
    status: str,
    aggregate_evidence: list[CompetencyEvidence],
    detected_gaps: list[str],
    misconceptions: list[str],
) -> str:
    if status == "improvement_needed":
        weak = [
            item for item in aggregate_evidence if item.score <= 0.45 and item.reliability >= 0.65
        ]
        if weak and (detected_gaps or misconceptions):
            return (
                "Reliable answer evidence and evaluator-identified reasoning gaps "
                "support this focus."
            )
        if weak:
            return "A reliable answer did not demonstrate the required technical depth."
        return "Repeated evidence remained below the target level."
    if status == "unresolved_contradiction":
        return (
            "Conflicting answer evidence needs a focused clarification before a gap is concluded."
        )
    if status == "insufficient_evidence":
        return (
            "The available answers are not sufficient to classify this area as a strength or gap."
        )
    if status == "not_assessed":
        return "This area was not reached during the session."
    if status == "answered_evaluation_unavailable":
        return (
            "You answered questions in this area, but evaluation was unavailable. "
            "No score penalty was applied."
        )
    if status == "below_target_estimate":
        return (
            "The conservative estimate is below target, but no well-supported deficiency "
            "was demonstrated. More evidence is needed."
        )
    return "The available independent evidence met the assessment threshold."


def _competency_fact(
    state: SessionCompetencyState,
    *,
    name: str,
    target: float,
    minimum_evidence: int,
    project_mode: bool,
    evidence: list[CompetencyEvidence],
    signals: dict[str, list[str]],
    answered_count: int = 0,
    asked_count: int = 0,
    incomplete_count: int = 0,
    open_conflict: bool = True,
) -> dict[str, object]:
    status = _classification(
        state,
        target,
        minimum_evidence,
        project_mode,
        evidence,
        signals["gaps"],
        signals["misconceptions"],
        open_conflict,
    )
    if state.evidence_count == 0 and answered_count:
        status = "insufficient_evidence" if incomplete_count else "answered_evaluation_unavailable"
    observed = _observed_score(evidence)
    score_confidence = _score_confidence(state, evidence, minimum_evidence)
    # Observed evidence leads the end-of-session score. The mastery component, which
    # lags behind its neutral prior, only tempers a single answer; with a second
    # independent piece of evidence the observed score carries 95% of the result, so
    # consistently excellent answers are reported as excellent (90+), not as ~80.
    observed_weight = 0.85 + 0.10 * min(1.0, state.independent_evidence_count / 2)
    evidence_score = (
        _clamp(observed * observed_weight + state.mastery * (1 - observed_weight))
        if observed is not None
        else None
    )
    return {
        "competency_id": state.competency_id,
        "name": name,
        "status": status,
        "presentation_status": {
            "strong_evidence": "STRONG_EVIDENCE",
            "demonstrated_strength": "STRONG_EVIDENCE",
            "meets_target": "MEETS_TARGET",
            "improvement_needed": "IMPROVEMENT_AREA",
            "below_target_estimate": "BELOW_TARGET_ESTIMATE",
            "answered_evaluation_unavailable": "ANSWERED_EVALUATION_UNAVAILABLE",
            "insufficient_evidence": "INSUFFICIENT_EVIDENCE",
            "unresolved_contradiction": "CONFLICTING_EVIDENCE",
            "not_assessed": "NOT_ASSESSED",
        }[status],
        "evaluation_state": (
            "ASSESSED"
            if evidence
            else "ANSWERED_EVALUATION_UNAVAILABLE"
            if answered_count
            else "INSUFFICIENT_VALID_EVIDENCE"
            if asked_count
            else "NOT_ASKED"
        ),
        "answered_count": answered_count,
        "mastery": round(state.mastery, 3),
        "target_mastery": round(target, 3),
        "uncertainty": round(state.uncertainty, 3),
        "missing_concepts": list(dict.fromkeys(signals["gaps"]))[:5]
        if status == "improvement_needed"
        else [],
        "confidence": round(1.0 - state.uncertainty, 3),
        "observed_score": round(observed, 3) if observed is not None else None,
        "evidence_score": round(evidence_score, 3) if evidence_score is not None else None,
        "score_confidence": round(score_confidence, 3),
        "reliable_gap": (
            None
            if project_mode
            or status != "improvement_needed"
            or state.independent_evidence_count < minimum_evidence
            or state.uncertainty > 0.40
            or state.contradiction_count
            else round(
                state.role_importance
                * max(0.0, target - state.mastery)
                * (1.0 - state.uncertainty),
                3,
            )
        ),
        "evidence_count": state.evidence_count,
        "independent_evidence_count": state.independent_evidence_count,
        "contradiction_count": state.contradiction_count,
        "evidence_summary": [decrypt_text(item.encrypted_quote) for item in evidence][:2],
        "misconceptions": signals["misconceptions"][:3]
        or (
            ["Conflicting evidence should be revisited in a future practice session."]
            if state.contradiction_count
            else []
        ),
        "assessment_basis": _assessment_basis(
            status, evidence, signals["gaps"], signals["misconceptions"]
        ),
        "next_practice": _next_practice(status, name),
        "evidence_screening_complete": bool(state.completed),
        "completion_scope": "Evidence screening, not proof of target mastery or overall readiness.",
    }


def _facts(db: Session, session: AssessmentSession) -> dict[str, object]:
    from app.assessment.measurement import measurement_summary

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
            select(CompetencyEvidence)
            .where(
                CompetencyEvidence.session_id == session.id,
                CompetencyEvidence.criterion_id == "aggregate",
            )
            .join(InterviewTurn, CompetencyEvidence.turn_id == InterviewTurn.id)
            .order_by(InterviewTurn.sequence, CompetencyEvidence.created_at, CompetencyEvidence.id)
        )
    )
    aggregate_by_competency: dict[str, list[CompetencyEvidence]] = {}
    for item in evidence:
        aggregate_by_competency.setdefault(item.competency_id, []).append(item)
    turns = list(db.scalars(select(InterviewTurn).where(InterviewTurn.session_id == session.id)))
    signals: dict[str, dict[str, list[str]]] = {}
    for turn in turns:
        signal_bucket = signals.setdefault(
            turn.primary_competency_id,
            {"gaps": [], "misconceptions": [], "contradictions": []},
        )
        # Legacy free-form strings have no independently validated evidence refs.
        # Existing saved reports are returned unchanged; new reports cannot promote
        # those strings into strengths, gaps or misconceptions. F02 storage is deferred.
        values: dict[str, object] = {}
        for source_key, target_key in (
            ("detected_gaps", "gaps"),
            ("possible_misconceptions", "misconceptions"),
            ("contradiction_signals", "contradictions"),
        ):
            raw = values.get(source_key, [])
            if isinstance(raw, list):
                signal_bucket[target_key].extend(str(value) for value in raw)
    competencies = [
        _competency_fact(
            state,
            name=names.get(state.competency_id, state.competency_id),
            target=targets.get(state.competency_id, 0.70),
            minimum_evidence=minimum_evidence.get(state.competency_id, 2),
            project_mode=project_mode,
            evidence=aggregate_by_competency.get(state.competency_id, []),
            signals=signals.get(
                state.competency_id,
                {"gaps": [], "misconceptions": [], "contradictions": []},
            ),
            asked_count=sum(turn.primary_competency_id == state.competency_id for turn in turns),
            answered_count=sum(
                turn.primary_competency_id == state.competency_id
                and turn.encrypted_answer is not None
                for turn in turns
            ),
            incomplete_count=sum(
                turn.primary_competency_id == state.competency_id
                and turn.status == "evaluated_without_evidence"
                and bool(turn.follow_up_signals.get("criterion_observations"))
                for turn in turns
            ),
        )
        for state in states
    ]
    by_turn = {item.id: item for item in turns}
    for fact in competencies:
        demonstrated = [
            by_turn[item.turn_id].difficulty
            for item in aggregate_by_competency.get(str(fact["competency_id"]), [])
            if item.score >= 0.70 and item.reliability >= 0.65 and item.turn_id in by_turn
        ]
        fact["highest_demonstrated_difficulty"] = max(demonstrated) if demonstrated else None
    skill_gaps: list[dict[str, object]] = []
    limitations: list[dict[str, str]] = []
    for competency_item in competencies:
        competency_id = str(competency_item["competency_id"])
        signal = signals.get(
            competency_id, {"gaps": [], "misconceptions": [], "contradictions": []}
        )
        if competency_item["status"] in {
            "not_assessed",
            "insufficient_evidence",
            "below_target_estimate",
            "answered_evaluation_unavailable",
        }:
            limitations.append(
                {
                    "competency_id": competency_id,
                    "name": str(competency_item["name"]),
                    "reason": str(competency_item["assessment_basis"]),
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
                    "assessment_basis": competency_item["assessment_basis"],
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
    from app.application.project_context import session_project

    project = session_project(db, session)
    if project_mode:
        critical_count = sum(state.role_importance >= 0.85 for state in states)
        minimum_turns = critical_count * 2
        limitations.append(
            {
                "competency_id": "session_scope",
                "name": "Selective project coverage",
                "reason": (
                    f"This project session has a {session.question_budget}-question budget. "
                    f"Two independent examples for its {critical_count} critical dimensions "
                    f"require at least {minimum_turns} primary-answer turns. "
                    "The budget is a limit, not a coverage guarantee; "
                    "unassessed dimensions are not weaknesses."
                ),
            }
        )
    return {
        "report_version": "checkpoint6.v1",
        "contradiction_history": [
            {
                "id": item.id,
                "competency_id": item.competency_id,
                "summary": decrypt_text(item.encrypted_conflict_summary),
                "status": item.status,
                "resolved_at": item.resolved_at.isoformat() if item.resolved_at else None,
            }
            for item in db.scalars(
                select(EvidenceContradiction).where(EvidenceContradiction.session_id == session.id)
            )
        ],
        "assessment_measurement": measurement_summary(
            [state.competency_id for state in states],
            list(db.scalars(select(InterviewTurn).where(InterviewTurn.session_id == session.id))),
            list(
                db.scalars(
                    select(CompetencyEvidence).where(CompetencyEvidence.session_id == session.id)
                )
            ),
        ),
        "session_id": session.id,
        "role_id": session.role_id,
        "role_name": role.name if role else None,
        "display_title": (
            role.name
            if role
            else str(project["name"])
            if project is not None
            else "Project Deep Dive"
        ),
        "mode": session.mode,
        "project": project,
        "skill_gaps": skill_gaps,
        "coverage_limitations": limitations,
        "practice_roadmap": roadmap,
        "stopping_reason": session.stopping_reason,
        "scoring": _final_scoring(competencies, states, project_mode),
        "competencies": competencies,
        "question_audit": question_audit(db, session),
        "resume_claims": resume_claims(db, session, competencies),
        "job_targeting": reviewed_targeting(session, role),
    }


def _next_practice(status: str, name: str) -> str:
    if status == "answered_evaluation_unavailable":
        return "Review your saved answers in Revision; try again when evaluation is available."
    if status in {"strong_evidence", "demonstrated_strength", "meets_target"}:
        return f"Practice a harder {name} scenario and explain deeper trade-offs."
    if status == "below_target_estimate":
        return (
            f"Use a different {name} scenario to clarify the target estimate; "
            "no verified weakness was established."
        )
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
        if item["status"]
        in {
            "insufficient_evidence",
            "not_assessed",
            "below_target_estimate",
            "answered_evaluation_unavailable",
        }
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


def _validated_report_narrative(output: ReportOutput, facts: dict[str, object]) -> str | None:
    """Extractive sections: application facts supply labels and allowed explanations."""
    competencies = facts["competencies"]
    assert isinstance(competencies, list)
    by_id = {item["competency_id"]: item for item in competencies}
    if not output.sections:
        return None
    sections, seen = [], set()
    for section in output.sections:
        fact = by_id.get(section.competency_id)
        if fact is None or section.competency_id in seen:
            return None
        seen.add(section.competency_id)
        if section.classification != fact["status"]:
            return None
        if section.explanation not in {fact["assessment_basis"], fact["next_practice"]}:
            return None
        evidence = fact["evidence_summary"]
        if len(set(section.evidence_indices)) != len(section.evidence_indices):
            return None
        if any(index < 0 or index >= len(evidence) for index in section.evidence_indices):
            return None
        if (
            fact["status"]
            in {"strong_evidence", "demonstrated_strength", "improvement_needed", "meets_target"}
            and not section.evidence_indices
        ):
            return None
        sections.append(
            f"{fact['name']}: {str(fact['status']).replace('_', ' ')}. {section.explanation}"
        )
        sections.extend(f"Answer evidence: {evidence[index]}" for index in section.evidence_indices)
    if seen != set(by_id):
        return None
    narrative = "\n\n".join(sections)
    # Never display an independently generated conclusion, including blanket readiness.
    if len(narrative) > 6000 or (output.narrative and output.narrative != narrative):
        return None
    return narrative


def ensure_report(db: Session, user: User, session: AssessmentSession) -> AssessmentReport:
    if session.user_id != user.id:
        raise HTTPException(status_code=404, detail="Session not found")
    if session.status != "completed":
        raise HTTPException(status_code=409, detail="Report is available after completion")
    existing = db.scalar(select(AssessmentReport).where(AssessmentReport.session_id == session.id))
    if existing is not None:
        if session.learning_purpose:
            from app.application.learning_execution import assessment_finalized

            assessment_finalized(db, session, existing)
        return existing
    facts = _facts(db, session)
    narrative = _fallback_narrative(facts)
    source = "fallback"
    from app.application.consent import hosted_allowed, read_consent

    if hosted_allowed(db, user.id):
        report_input = {
            key: facts[key]
            for key in (
                "display_title",
                "mode",
                "competencies",
                "skill_gaps",
                "coverage_limitations",
                "scoring",
            )
        }
        # Audit history and pasted JD text are not needed to explain finalized results.
        result = write_report(
            owned_adapter(get_agent_adapter(), user.id, f"report:{session.id}"),
            json.dumps(report_input),
        )
        output = result.payload if isinstance(result.payload, ReportOutput) else None
        validated_narrative = _validated_report_narrative(output, facts) if output else None
        db.add(
            AgentCall(
                session_id=session.id,
                operation_id=db.scalar(
                    select(InterviewOperation.id).where(
                        InterviewOperation.session_id == session.id,
                        InterviewOperation.active_slot == 1,
                    )
                ),
                agent_role=AgentRole.REPORT.value,
                model_id=result.model_id,
                **call_metadata(result),
                returned_model_id=result.returned_model_id,
                outcome=result.outcome,
                failure_code=result.failure_code
                or ("report_facts_rejected" if output and validated_narrative is None else None),
                latency_ms=result.latency_ms,
                request_count=result.request_count,
                prompt_tokens=result.prompt_tokens,
                completion_tokens=result.completion_tokens,
                http_status=result.http_status,
                schema_valid=isinstance(result.payload, ReportOutput),
                application_accepted=validated_narrative is not None,
                fallback_used=validated_narrative is None,
            )
        )
        if validated_narrative is not None:
            narrative, source = validated_narrative, "model"
    report = AssessmentReport(
        session_id=session.id,
        facts=facts,
        encrypted_narrative=encrypt_text(narrative),
        narrative_source=source,
    )
    db.add(report)
    consent = read_consent(db, user.id)
    if consent and consent.long_term_memory and session.role_id is not None:
        _merge_memory(db, user, session, facts)
    db.flush()
    if session.learning_purpose:
        from app.application.learning_execution import assessment_finalized

        assessment_finalized(db, session, report)
    return report


def _merge_memory(
    db: Session, user: User, session: AssessmentSession, facts: dict[str, object]
) -> None:
    competencies = facts["competencies"]
    assert isinstance(competencies, list)
    for item in competencies:
        # Only supported classifications may become progress evidence. Neutral
        # priors from unavailable or insufficient evaluation are not measurements.
        if item["status"] not in {"strong_evidence", "meets_target", "improvement_needed"}:
            continue
        if item.get("observed_score") is None:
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
    facts = deepcopy(report.facts)
    facts.setdefault("report_version", "historical")
    facts.setdefault("mode", "adaptive_role")
    facts.setdefault("project", None)
    facts.setdefault("skill_gaps", [])
    facts.setdefault("coverage_limitations", [])
    facts.setdefault("practice_roadmap", [])
    facts.setdefault(
        "scoring",
        {
            "version": "legacy",
            "label": "More evidence needed",
            "overall_score": None,
            "coverage_percent": 0,
            "confidence_percent": 0,
            "assessed_area_count": 0,
            "total_area_count": len(cast(list[object], facts.get("competencies", []))),
            "is_provisional": True,
            "basis": "This historical report predates final evidence scoring.",
        },
    )
    historical_competencies = facts.get("competencies", [])
    if isinstance(historical_competencies, list):
        for item in historical_competencies:
            if isinstance(item, dict):
                item.setdefault(
                    "assessment_basis",
                    "This historical report predates the detailed evidence basis.",
                )
                item.setdefault("score_confidence", 0.0)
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
            "competency_name": next(
                (
                    competency.name
                    for competency in role.competencies
                    if competency.id == item.competency_id
                ),
                item.competency_id,
            )
            if (role := get_role(item.role_id))
            else item.competency_id,
            "status": item.status,
            "mastery_summary": round(item.mastery_summary, 3),
            "evidence_sessions": item.evidence_sessions,
            "updated_at": item.updated_at,
        }
        for item in memories
    ]
