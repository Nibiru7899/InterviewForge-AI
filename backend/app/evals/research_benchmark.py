"""Controlled policy comparison, not a model-quality or human-accuracy experiment."""

from statistics import mean, median
from typing import cast

from app.assessment.objectives import select_objective
from app.assessment.policies import InterviewPolicy
from app.assessment.questions import get_questions
from app.assessment.ranker import select_question, stopping_reason
from app.assessment.skill_state import SkillState
from app.infrastructure.models import InterviewTurn, SessionCompetencyState
from app.roles.catalog import get_role


def compare_policies() -> dict[str, object]:
    role = get_role("backend-engineer")
    assert role is not None
    runs: list[dict[str, object]] = []
    for strategy in ("fixed", "legacy_heuristic", "adaptive_70_30", "utility_optimized"):
        for fixture, score in (("strong", 0.90), ("partial", 0.60), ("limited", 0.30)):
            states = [
                SessionCompetencyState(
                    session_id="fixture",
                    competency_id=item.id,
                    role_importance=item.importance,
                    mastery=0.5,
                    uncertainty=1.0,
                    evidence_count=0,
                    independent_evidence_count=0,
                    contradiction_count=0,
                    completed=False,
                    familiarity={
                        topic.id: {"mentioned_in_resume": index < 3} for topic in item.subtopics
                    },
                )
                for index, item in enumerate(role.competencies)
            ]
            skills = {
                item.competency_id: SkillState(item.competency_id, item.role_importance)
                for item in states
            }
            asked: set[str] = set()
            families: set[str] = set()
            history: list[InterviewTurn] = []
            redundant = seconds = 0
            stop = "question_budget_exhausted"
            for index in range(12):
                stop = stopping_reason(states, index, 12) or "question_budget_exhausted"
                if stop != "question_budget_exhausted":
                    break
                if strategy == "adaptive_70_30":
                    objective, _, _ = select_objective(
                        role.id,
                        states,
                        history,
                        None,
                        None,
                        "switch_competency",
                        None,
                        "optimized_adaptive",
                    )
                    if objective is None:
                        stop = "no_eligible_objective"
                        break
                    identity, competency, family = (
                        objective.signature,
                        objective.competency_id,
                        objective.evidence_family,
                    )
                    duration = 180  # Explicit fixture estimate, not observed candidate time.
                    history.append(
                        InterviewTurn(
                            assessment_objective=objective.payload(),
                            question_signature=identity,
                            primary_competency_id=competency,
                            difficulty=objective.difficulty,
                        )
                    )
                else:
                    policy = (
                        InterviewPolicy.OPTIMIZED_ADAPTIVE
                        if strategy == "utility_optimized"
                        else InterviewPolicy(strategy)
                    )
                    selected = select_question(policy, get_questions(role.id), states, asked)
                    if selected.question is None:
                        stop = selected.stopping_reason or "no_eligible_question"
                        break
                    question = selected.question
                    identity, competency, family, duration = (
                        question.id,
                        question.primary_competency_id,
                        question.novelty_family,
                        question.estimated_seconds,
                    )
                redundant += int(family in families)
                families.add(family)
                asked.add(identity)
                seconds += duration
                skill = skills[competency]
                skill.apply_evidence(score, 0.90, family)
                state = next(item for item in states if item.competency_id == competency)
                for attr in (
                    "mastery",
                    "uncertainty",
                    "evidence_count",
                    "independent_evidence_count",
                    "contradiction_count",
                ):
                    setattr(state, attr, getattr(skill, attr))
            runs.append(
                {
                    "strategy": strategy,
                    "fixture": fixture,
                    "questions": len(asked),
                    "estimated_duration_seconds": seconds,
                    "competency_coverage": sum(item.evidence_count > 0 for item in states)
                    / len(states),
                    "redundant_evidence_family_rate": redundant / max(1, len(asked)),
                    "remaining_uncertainty": mean(item.uncertainty for item in states),
                    "independent_evidence": sum(item.independent_evidence_count for item in states),
                    "contradiction_resolution_rate": None,
                    "stopping_reason": stop,
                    "model_requests": 0,
                    "input_tokens": None,
                    "output_tokens": None,
                    "p50_model_latency_ms": None,
                    "p95_model_latency_ms": None,
                    "fallback_rate": None,
                    "asr_latency_ms": None,
                    "skill_estimation_error": None,
                }
            )
    return {
        "scope": "Offline scripted evaluator fixtures; 3 profiles × 4 policies, no model calls.",
        "limitations": [
            "70/30 uses objectives; others use the catalog. Wording quality is not compared.",
            "Scores are scripted, not human labels. No claim of policy superiority or accuracy.",
            "Duration is estimated. No contradictions, ASR, tokens or model latency measured here.",
            "Legacy heuristic is a documented new baseline, not preserved prior behavior.",
        ],
        "summaries": [
            {
                "strategy": strategy,
                "average_questions": mean(
                    cast(int, item["questions"]) for item in runs if item["strategy"] == strategy
                ),
                "median_questions": median(
                    cast(int, item["questions"]) for item in runs if item["strategy"] == strategy
                ),
            }
            for strategy in ("fixed", "legacy_heuristic", "adaptive_70_30", "utility_optimized")
        ],
        "runs": runs,
    }
