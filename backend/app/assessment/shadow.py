"""Conservative observational recommendations. No score or report authority."""

import math
from dataclasses import dataclass


@dataclass(frozen=True)
class Observation:
    family: str
    score: float
    reliability: float
    structurally_accepted: bool = True
    independently_reviewed: bool = False


def assess(
    observations: list[Observation],
    *,
    unavailable: bool = False,
    recorded_conflict: bool = False,
    minimum: int = 2,
) -> dict[str, object]:
    accepted = [
        o
        for o in observations
        if o.structurally_accepted
        and o.family
        and math.isfinite(o.score)
        and 0 <= o.score <= 1
        and math.isfinite(o.reliability)
        and 0 < o.reliability <= 1
    ]
    families: dict[str, list[Observation]] = {}
    for item in accepted:
        families.setdefault(item.family, []).append(item)
    conflicting = recorded_conflict or bool(
        accepted and max(o.score for o in accepted) - min(o.score for o in accepted) >= 0.55
    )
    strong = sum(
        all(o.score >= 0.7 and o.reliability >= 0.65 for o in group) for group in families.values()
    )
    verified = bool(accepted) and all(o.independently_reviewed for o in accepted)
    strength = "strong_accepted" if strong >= minimum else "weak_or_insufficient"
    if conflicting:
        recommendation = "contradictory_evidence"
    elif unavailable and not accepted:
        recommendation = "evaluation_unavailable"
    elif verified and strong >= minimum:
        recommendation = "evidence_sufficient"
    else:
        recommendation = "more_targeted_evidence_needed"
    return {
        "version": "assessment-shadow.v1",
        "structural_status": "accepted" if accepted else "no_accepted_evidence",
        "semantic_status": "independently_reviewed" if verified else "unverified",
        "evidence_strength": strength,
        "independent_families": len(families),
        "dependent_observations": len(accepted) - len(families),
        "recommendation": recommendation,
        "measurement_uncertainty": "conflicting_observations"
        if conflicting
        else "insufficient_observations"
        if len(families) < minimum
        else "semantic_validation_pending"
        if not verified
        else "not_calibrated",
        "decision_confidence": "not_calibrated",
        "current_evaluation_status": "unavailable" if unavailable else "available",
        "statistical_probability": None,
    }
