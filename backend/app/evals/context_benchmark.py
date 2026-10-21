"""Controlled selector experiment; synthetic scores are not human/model quality ratings."""

import importlib.util
import json
import sys
import time
from collections import defaultdict
from pathlib import Path
from statistics import mean

from app.application.interviews import _objective_question
from app.assessment.objectives import Objective, repeats, select_objective, validate_objective
from app.assessment.questions import get_questions
from app.assessment.skill_state import SkillState
from app.infrastructure.models import InterviewTurn, SessionCompetencyState
from app.roles.catalog import get_active_roles

ROOT = Path(__file__).resolve().parents[3]
OUT = ROOT / "docs/verification/batch2"
CASES = (
    "no_resume",
    "no_overlap",
    "confirmed_context",
    "spontaneous",
    "repeated",
    "denied",
    "strong",
    "partial",
    "incorrect",
    "unclear",
    "contradiction",
    "provider_failure",
)
POLICIES = ("incumbent", "current_default", "fixed_reviewed", "none", "50/50", "70/30", "80/20")


def run() -> dict[str, object]:
    source = OUT / "incumbent/assessment-objectives.py"
    spec = importlib.util.spec_from_file_location("frozen_batch2_objectives", source)
    assert spec and spec.loader
    frozen = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = frozen
    spec.loader.exec_module(frozen)
    rows = []
    for role in get_active_roles():
        for case in CASES:
            for variant in POLICIES:
                states = [
                    SessionCompetencyState(
                        session_id="bench",
                        competency_id=c.id,
                        role_importance=c.importance,
                        mastery=0.5,
                        uncertainty=1.0,
                        evidence_count=0,
                        independent_evidence_count=0,
                        contradiction_count=0,
                        completed=False,
                        familiarity={},
                    )
                    for c in role.competencies
                ]
                skills = {
                    s.competency_id: SkillState(
                        competency_id=s.competency_id, importance=s.role_importance
                    )
                    for s in states
                }
                context_topic = role.competencies[4].subtopics[0].id
                if case == "confirmed_context":
                    states[4].familiarity = {context_topic: {"mentioned_in_resume": True}}
                history: list[InterviewTurn] = []
                wordings: list[str] = []
                anchors: list[dict[str, object]] = []
                rejections = 0
                preferred, intent, difficulty = None, "switch_competency", None
                fixed = [
                    Objective(
                        c.id,
                        c.subtopics[index],
                        "mechanism",
                        "normal_operation",
                        0.35,
                        "fixed_reviewed",
                        None,
                    )
                    for index in (0, 1)
                    for c in role.competencies
                ]
                started = time.perf_counter()
                for step in range(12):
                    objective = None
                    for _ in range(1000):
                        if variant == "fixed_reviewed":
                            objective = fixed.pop(0) if fixed else None
                        else:
                            if variant == "incumbent":
                                objective, _, _ = frozen.select_objective(
                                    role.id,
                                    states,
                                    history,
                                    None,
                                    preferred,
                                    intent,
                                    difficulty,
                                    "optimized_adaptive",
                                )
                            else:
                                objective, _, _ = select_objective(
                                    role.id,
                                    states,
                                    history,
                                    None,
                                    preferred,
                                    intent,
                                    difficulty,
                                    "optimized_adaptive",
                                    context_anchors=anchors,
                                    context_policy="incumbent"
                                    if variant == "current_default"
                                    else variant,
                                    remaining_questions=12 - step,
                                )
                        if objective is None:
                            break
                        reference = next(
                            q
                            for q in get_questions(role.id)
                            if q.primary_competency_id == objective.competency_id
                        )
                        question = _objective_question(reference, objective, None)
                        if not validate_objective(question.template, objective, None) and not any(
                            repeats(question.template, old) for old in wordings
                        ):
                            break
                        rejections += 1
                        history.append(
                            InterviewTurn(
                                session_id="rejected", question_signature=objective.signature
                            )
                        )
                    if objective is None:
                        break
                    wordings.append(question.template)
                    history.append(
                        InterviewTurn(
                            session_id="bench",
                            sequence=step + 1,
                            primary_competency_id=objective.competency_id,
                            question_signature=objective.signature,
                            assessment_objective=objective.payload(),
                        )
                    )
                    score = (
                        0.95
                        if case == "strong"
                        else 0.2
                        if case in {"incorrect", "unclear"}
                        else 0.6
                    )
                    skill = skills[objective.competency_id]
                    if case != "provider_failure":
                        family = (
                            objective.competency_id
                            if case == "repeated"
                            else objective.evidence_family
                        )
                        skill.apply_evidence(score, 1.0, family)
                        state = next(
                            s for s in states if s.competency_id == objective.competency_id
                        )
                        for field in (
                            "mastery",
                            "uncertainty",
                            "evidence_count",
                            "independent_evidence_count",
                        ):
                            setattr(state, field, getattr(skill, field))
                    if step == 0 and case in {"spontaneous", "denied", "repeated"}:
                        anchors = [
                            {
                                "topic_id": context_topic,
                                "sequence": 1,
                                "source_valid": True,
                                "stance": "introduced" if case == "spontaneous" else case,
                                "probe_eligible": case == "spontaneous",
                            }
                        ]
                    previous_intent = intent
                    intent = (
                        "increase_difficulty"
                        if score >= 0.78 and objective.difficulty < 0.65
                        else (
                            "verify_gap"
                            if score < 0.45 and previous_intent != "verify_gap"
                            else "switch_competency"
                        )
                    )
                    if case == "contradiction" and step == 1:
                        intent = "resolve_contradiction"
                    preferred = objective.competency_id if intent != "switch_competency" else None
                    difficulty = (
                        min(0.65, objective.difficulty + 0.15)
                        if score >= 0.78
                        else 0.25
                        if score < 0.45
                        else 0.35
                    )
                asked = [t for t in history if t.session_id == "bench"]
                covered = {t.primary_competency_id for t in asked}
                total_importance = sum(c.importance for c in role.competencies)
                rows.append(
                    {
                        "role": role.id,
                        "case": case,
                        "policy": variant,
                        "questions": len(asked),
                        "breadth": len(covered) / len(states),
                        "weighted_breadth": sum(
                            c.importance for c in role.competencies if c.id in covered
                        )
                        / total_importance,
                        "independent_evidence": sum(s.independent_evidence_count for s in states),
                        "repeated_objectives": len(asked)
                        - len({t.question_signature for t in asked}),
                        "wording_rejections": rejections,
                        "selector_ms": (time.perf_counter() - started) * 1000,
                        "objectives": [t.assessment_objective for t in asked],
                    }
                )
    groups: dict[str, list[dict[str, object]]] = defaultdict(list)
    for row in rows:
        groups[str(row["policy"])].append(row)
    result: dict[str, object] = {
        "scope": (
            "36 authored role/scenario combinations, 252 runs; "
            "deterministic selector simulation only"
        ),
        "human_objective_ratings": None,
        "real_provider_requests": 0,
        "real_tokens": None,
        "billing": None,
        "promotion": (
            "None: retain incumbent default; these software fixtures cannot "
            "establish reliable human-quality advantage."
        ),
        "summary": {
            policy: {
                metric: mean(float(str(r[metric])) for r in values)
                for metric in (
                    "questions",
                    "breadth",
                    "weighted_breadth",
                    "independent_evidence",
                    "repeated_objectives",
                    "wording_rejections",
                    "selector_ms",
                )
            }
            for policy, values in groups.items()
        },
        "runs": rows,
    }
    (OUT / "policy-comparison.json").write_text(json.dumps(result, indent=2), encoding="utf-8")
    return result


if __name__ == "__main__":
    result = run()
    print(json.dumps({"summary": result["summary"], "promotion": result["promotion"]}, indent=2))
