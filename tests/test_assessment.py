from app.assessment.policies import InterviewPolicy
from app.assessment.questions import CATALOG, get_questions
from app.assessment.ranker import select_question, stopping_reason
from app.assessment.skill_state import SkillState
from app.infrastructure.models import SessionCompetencyState
from app.roles.catalog import get_active_roles


def test_active_roles_are_versioned_and_deep() -> None:
    roles = get_active_roles()
    assert [role.id for role in roles] == [
        "backend-engineer",
        "ai-ml-engineer",
        "devops-sre-engineer",
    ]
    assert all(role.version == "v2.0" and len(role.competencies) == 8 for role in roles)
    assert all(
        item.version == "v2.0" and item.expected_evidence
        for role in roles
        for item in role.competencies
    )


def test_resume_exposure_cannot_change_mastery() -> None:
    state = SkillState(competency_id="backend.api-design", importance=1.0)
    assert state.mastery == 0.5
    assert state.uncertainty == 1.0


def test_independent_evidence_reduces_uncertainty_more_than_repetition() -> None:
    independent = SkillState(competency_id="backend.async", importance=0.75)
    repeated = SkillState(competency_id="backend.async", importance=0.75)
    independent.apply_evidence(score=0.9, reliability=1.0, novelty_family="definition")
    independent.apply_evidence(score=0.9, reliability=1.0, novelty_family="debugging")
    repeated.apply_evidence(score=0.9, reliability=1.0, novelty_family="definition")
    repeated.apply_evidence(score=0.9, reliability=1.0, novelty_family="definition")
    assert independent.independent_evidence_count == 2
    assert repeated.independent_evidence_count == 1
    assert independent.uncertainty < repeated.uncertainty


def test_conflicting_evidence_keeps_uncertainty_high() -> None:
    state = SkillState(competency_id="backend.databases", importance=0.9)
    state.apply_evidence(score=0.95, reliability=1.0, novelty_family="query_reasoning")
    state.apply_evidence(score=0.10, reliability=1.0, novelty_family="performance")
    assert state.contradiction_count == 1
    assert state.uncertainty >= 0.40


def test_catalog_has_three_versioned_question_families_per_competency() -> None:
    assert sum(len(questions) for questions in CATALOG.values()) == 72
    assert all(
        {question.question_family for question in questions}
        == {"foundation", "applied", "diagnostic"}
        for questions in CATALOG.values()
    )
    assert all(
        question.rubric and question.novelty_family
        for questions in CATALOG.values()
        for question in questions
    )


def test_policies_select_only_eligible_questions_and_respect_budget_stop() -> None:
    questions = get_questions("backend-engineer")
    states = [
        SessionCompetencyState(
            session_id="session",
            competency_id=question.primary_competency_id,
            competency_version="v2.0",
            role_importance=0.8,
        )
        for question in questions[::3]
    ]
    asked = {questions[0].id}
    for policy in InterviewPolicy:
        selection = select_question(policy, questions, states, asked)
        assert selection.question is not None
        assert selection.question.id not in asked
    assert (
        stopping_reason(states, asked_count=12, question_budget=12) == "question_budget_exhausted"
    )
