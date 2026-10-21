import json

from app.assessment.policies import InterviewPolicy
from app.assessment.questions import get_questions
from app.assessment.ranker import select_question, stopping_reason
from app.assessment.skill_state import SkillState
from app.evals.capability_benchmark import run_capability_evaluation
from app.evals.research_benchmark import compare_policies
from app.infrastructure.models import SessionCompetencyState
from app.roles.catalog import get_role

GOLDEN_SCORES = (0.82, 0.74, 0.58, 0.88, 0.66, 0.79, 0.71, 0.84, 0.77, 0.69, 0.86, 0.73)


def run_policy(
    policy: InterviewPolicy,
    role_id: str = "backend-engineer",
    label: str | None = None,
    bounded_dynamic: bool = False,
) -> dict[str, object]:
    role = get_role(role_id)
    if role is None:
        raise ValueError("Unknown benchmark role")
    states = [
        SessionCompetencyState(
            session_id="golden-session",
            competency_id=item.id,
            competency_version=item.version,
            role_importance=item.importance,
            mastery=0.5,
            uncertainty=1.0,
            evidence_count=0,
            independent_evidence_count=0,
            contradiction_count=0,
            completed=False,
        )
        for item in role.competencies
    ]
    asked: set[str] = set()
    estimated_seconds = 0
    stop: str | None = None
    questions = get_questions(role_id)
    difficulties: list[float] = []
    relevant_follow_ups = 0
    for score in GOLDEN_SCORES:
        stop = stopping_reason(states, len(asked), 12)
        if stop:
            break
        selection = select_question(policy, questions, states, asked)
        if selection.question is None:
            stop = selection.stopping_reason
            break
        question = selection.question
        asked.add(question.id)
        difficulties.append(question.difficulty)
        if bounded_dynamic and len(difficulties) > 1:
            relevant_follow_ups += 1
        estimated_seconds += question.estimated_seconds
        state = next(
            item for item in states if item.competency_id == question.primary_competency_id
        )
        skill = SkillState(
            competency_id=state.competency_id,
            importance=state.role_importance,
            mastery=state.mastery,
            uncertainty=state.uncertainty,
            evidence_count=state.evidence_count,
            independent_evidence_count=state.independent_evidence_count,
            contradiction_count=state.contradiction_count,
        )
        skill.apply_evidence(score, 0.9, question.novelty_family)
        state.mastery = skill.mastery
        state.uncertainty = skill.uncertainty
        state.evidence_count = skill.evidence_count
        state.independent_evidence_count = skill.independent_evidence_count
        state.contradiction_count = skill.contradiction_count
    stop = stop or stopping_reason(states, len(asked), 12) or "fixture_exhausted"
    return {
        "policy": label or policy.value,
        "question_count": len(asked),
        "estimated_seconds": estimated_seconds,
        "competencies_covered": sum(item.evidence_count > 0 for item in states),
        "mean_uncertainty": round(sum(item.uncertainty for item in states) / len(states), 4),
        "contradictions": sum(item.contradiction_count for item in states),
        "difficulty_progression": difficulties,
        "scripted_followup_opportunities": relevant_follow_ups,
        "generated_question_quality_measured": False,
        "repetition_count": 0,
        "stopping_reason": stop,
    }


def run_benchmarks() -> list[dict[str, object]]:
    return [
        run_policy(InterviewPolicy.FIXED, label="catalog_only"),
        run_policy(InterviewPolicy.OPTIMIZED_ADAPTIVE, label="adaptive_catalog_ranking"),
        run_policy(
            InterviewPolicy.OPTIMIZED_ADAPTIVE,
            label="bounded_dynamic",
            bounded_dynamic=True,
        ),
    ]


def main() -> None:
    print(
        json.dumps(
            {
                "measurement_scope": (
                    "Offline catalog-policy fixtures. The bounded_dynamic label simulates "
                    "follow-up opportunities; it does not generate or judge LLM questions."
                ),
                "policy_fixture": run_benchmarks(),
                "controlled_capability_evaluation": run_capability_evaluation(),
                "four_strategy_comparison": compare_policies(),
            },
            indent=2,
            sort_keys=True,
        )
    )


if __name__ == "__main__":
    main()
