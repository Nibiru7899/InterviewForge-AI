from app.application.reports import _classification, _final_scoring
from app.infrastructure.models import CompetencyEvidence, SessionCompetencyState


def _state(**updates: object) -> SessionCompetencyState:
    state = SessionCompetencyState(
        session_id="session",
        competency_id="project.architecture",
        competency_version="v1.0",
        role_importance=0.95,
        mastery=0.45,
        uncertainty=0.55,
        evidence_count=1,
        independent_evidence_count=1,
    )
    for key, value in updates.items():
        setattr(state, key, value)
    return state


def _weak_evidence() -> CompetencyEvidence:
    return CompetencyEvidence(
        session_id="session",
        turn_id="turn",
        competency_id="project.architecture",
        criterion_id="aggregate",
        novelty_family="project.architecture.verify_gap",
        score=0.25,
        reliability=0.85,
        start_offset=0,
        end_offset=12,
        encrypted_quote="ciphertext",
    )


def test_project_gap_needs_independence_even_with_grounded_weakness() -> None:
    state = _state()
    assert _classification(state, project_mode=True) == "insufficient_evidence"
    assert (
        _classification(
            state,
            project_mode=True,
            aggregate_evidence=[_weak_evidence()],
            detected_gaps=["Could not explain the API-to-database boundary."],
        )
        == "insufficient_evidence"
    )


def test_role_gap_signal_does_not_override_independence_requirement() -> None:
    state = _state(competency_id="backend.api-design")
    assert _classification(state, aggregate_evidence=[_weak_evidence()]) == "insufficient_evidence"
    assert (
        _classification(
            state,
            aggregate_evidence=[_weak_evidence()],
            misconceptions=["Confused transaction isolation with API retries."],
        )
        == "insufficient_evidence"
    )


def test_final_score_uses_validated_evidence_and_excludes_missing_areas() -> None:
    assessed = _state(
        competency_id="backend.python",
        role_importance=1.0,
        mastery=0.60,
        uncertainty=0.20,
        evidence_count=2,
        independent_evidence_count=2,
    )
    unassessed = _state(
        competency_id="backend.databases",
        role_importance=0.90,
        evidence_count=0,
        independent_evidence_count=0,
    )
    result = _final_scoring(
        [
            {
                "competency_id": "backend.python",
                "status": "strong_evidence",
                "evidence_score": 0.75,
                "score_confidence": 0.84,
            },
            {
                "competency_id": "backend.databases",
                "status": "insufficient_evidence",
                "evidence_score": None,
                "score_confidence": 0.0,
            },
        ],
        [assessed, unassessed],
        project_mode=False,
    )
    assert result["overall_score"] == 75
    assert result["coverage_percent"] == 53
    assert result["confidence_percent"] == 84
    assert result["is_provisional"] is True


def test_final_score_refuses_to_score_without_validated_evidence() -> None:
    result = _final_scoring(
        [
            {
                "competency_id": "backend.python",
                "status": "unresolved_contradiction",
                "evidence_score": 0.20,
                "score_confidence": 0.50,
            }
        ],
        [_state(competency_id="backend.python")],
        project_mode=False,
    )
    assert result["overall_score"] is None
    assert result["assessed_area_count"] == 0
