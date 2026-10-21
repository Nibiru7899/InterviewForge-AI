"""Compare identical objective selectors, enabling only measurement terms in B."""

import json
from statistics import mean
from typing import cast

from app.assessment.measurement import directional_redundancy, measurement_summary
from app.assessment.objectives import select_objective
from app.assessment.skill_state import SkillState
from app.infrastructure.models import CompetencyEvidence, InterviewTurn, SessionCompetencyState
from app.roles.catalog import get_role


def run() -> dict[str, object]:
    role = get_role("backend-engineer")
    assert role
    results = []
    for enabled in (False, True):
        for fixture, score in (("strong", 0.9), ("partial", 0.6), ("limited", 0.3)):
            states = [
                SessionCompetencyState(
                    session_id="fixture",
                    competency_id=item.id,
                    role_importance=item.importance,
                    mastery=0.5,
                    uncertainty=1.0,
                    completed=False,
                    evidence_count=0,
                    independent_evidence_count=0,
                    contradiction_count=0,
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
            turns: list[InterviewTurn] = []
            evidence: list[CompetencyEvidence] = []
            redundancies: list[float] = []
            basis = [item.competency_id for item in states]
            for index in range(12):
                measurements = measurement_summary(basis, turns, evidence)
                objective, _, _ = select_objective(
                    role.id,
                    states,
                    turns,
                    None,
                    None,
                    "switch_competency",
                    None,
                    "optimized_adaptive",
                    measurement=measurements if enabled else None,
                )
                if objective is None:
                    break
                vector = {objective.competency_id: 1.0}
                redundancies.append(
                    directional_redundancy(
                        vector, cast(list[dict[str, float]], measurements["vectors"])
                    )
                )
                turn = InterviewTurn(
                    id=f"fixture-{index}",
                    session_id="fixture",
                    primary_competency_id=objective.competency_id,
                    question_signature=objective.signature,
                    assessment_objective=objective.payload(),
                    difficulty=objective.difficulty,
                )
                turns.append(turn)
                for criterion in ("aggregate", "synthetic-criterion"):
                    evidence.append(
                        CompetencyEvidence(
                            turn_id=turn.id,
                            competency_id=objective.competency_id,
                            criterion_id=criterion,
                            novelty_family=objective.evidence_family,
                            score=score,
                            reliability=0.9,
                            start_offset=0,
                            end_offset=8,
                        )
                    )
                skill = skills[objective.competency_id]
                skill.apply_evidence(score, 0.9, objective.evidence_family)
                state = next(s for s in states if s.competency_id == objective.competency_id)
                for attr in (
                    "mastery",
                    "uncertainty",
                    "evidence_count",
                    "independent_evidence_count",
                    "contradiction_count",
                ):
                    setattr(state, attr, getattr(skill, attr))
                state.completed = (
                    skill.independent_evidence_count >= 2
                    and skill.uncertainty <= 0.25
                    and not skill.contradiction_count
                )
            summary = measurement_summary(basis, turns, evidence)
            results.append(
                {
                    "strategy": "measurement_aware" if enabled else "existing_objective",
                    "fixture": fixture,
                    "questions": len(turns),
                    "competency_coverage": sum(s.evidence_count > 0 for s in states) / len(states),
                    "mean_measurement_coverage": mean(
                        cast(dict[str, float], summary["coverage"]).values()
                    ),
                    "remaining_uncertainty": mean(s.uncertainty for s in states),
                    "directional_redundancy": mean(redundancies) if redundancies else 0,
                    "independent_evidence": sum(s.independent_evidence_count for s in states),
                    "effective_rank": summary["effective_rank"],
                    "matrix_rank": summary["matrix_rank"],
                    "estimated_seconds": len(turns) * 180,
                    "stopping_reason": "question_budget" if len(turns) == 12 else "no_objective",
                }
            )
    return {
        "scope": (
            "Six offline simulations; identical scores/reliability/objective space, "
            "not human or LLM quality"
        ),
        "policy_version": "measurement-policy.v1",
        "runs": results,
        "limitations": [
            "Primary-only vectors limit directional diversity",
            "Versioned weights are hypotheses, not scientifically optimal",
            "Estimated time is not observed latency",
        ],
    }


if __name__ == "__main__":
    print(json.dumps(run(), indent=2))
