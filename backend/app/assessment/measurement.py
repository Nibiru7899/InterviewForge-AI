"""Measurement capability and observed coverage, never an extra candidate score."""

import math
from dataclasses import dataclass
from typing import TypedDict

from app.infrastructure.models import CompetencyEvidence, InterviewTurn

MEASUREMENT_VERSION = "measurement.v1"


@dataclass(frozen=True)
class MeasurementPolicy:
    version: str = "measurement-policy.v1"
    coverage_gain_weight: float = 0.20
    redundancy_weight: float = 0.05


POLICY = MeasurementPolicy()

EXPERIMENT_VERSION = "measurement-experiment.v1"
# objectives.v1 generates these descriptions from its primary competency only.
# No criterion authorizes secondary competency evidence.
CRITERION_METHODS = {"concept": "mechanism", "tradeoff": "decision", "verification": "validation"}


class CriterionTarget(TypedDict):
    version: str
    criterion_id: str
    method: str
    description: str


def criterion_mapping(version: str, criterion_id: str, competency_id: str) -> dict[str, float]:
    """Reviewed primary-only contract; unknown/legacy rubrics require explicit review."""
    if version != "objectives.v1" or criterion_id not in CRITERION_METHODS:
        return {}
    return {competency_id: 1.0}


def information_gains(
    basis: list[str], observations: list[dict[str, float]], candidates: list[dict[str, float]]
) -> list[float]:
    """Unit-weight D-optimal design proxy. M=I+sum(aa'), Cholesky, no inverse."""
    if len(set(basis)) != len(basis):
        raise ValueError("Duplicate measurement basis")
    size = len(basis)

    def row(vector: dict[str, float]) -> list[float]:
        if set(vector) - set(basis):
            raise ValueError("Unknown measurement dimension")
        normalized = normalize_vector(vector)
        return [normalized.get(key, 0.0) for key in basis]

    matrix = [[float(i == j) for j in range(size)] for i in range(size)]
    for vector in observations:
        values = row(vector)
        for i in range(size):
            for j in range(size):
                matrix[i][j] += values[i] * values[j]
    lower = [[0.0] * size for _ in basis]
    for i in range(size):
        for j in range(i + 1):
            value = matrix[i][j] - sum(lower[i][k] * lower[j][k] for k in range(j))
            lower[i][j] = math.sqrt(value) if i == j else value / lower[j][j]
    gains = []
    for vector in candidates:
        values = row(vector)
        solved = [0.0] * size
        for i in range(size):
            solved[i] = (values[i] - sum(lower[i][j] * solved[j] for j in range(i))) / lower[i][i]
        gain = math.log1p(sum(value * value for value in solved))
        if not math.isfinite(gain):
            raise ValueError("Nonfinite information gain")
        gains.append(gain)
    return gains


def independent_observations(
    basis: list[str], turns: list[InterviewTurn], evidence: list[CompetencyEvidence]
) -> list[dict[str, float]]:
    """One primary observation per accepted family; scores/reliability are not precision."""
    by_turn = {turn.id: turn for turn in turns}
    aggregates = {
        (item.turn_id, item.competency_id, item.novelty_family)
        for item in evidence
        if item.criterion_id == "aggregate"
        and item.turn_id in by_turn
        and item.session_id == by_turn[item.turn_id].session_id
        and math.isfinite(item.reliability)
        and 0 < item.reliability <= 1
    }
    families: dict[tuple[str, str], dict[str, float]] = {}
    for item in evidence:
        turn = by_turn.get(item.turn_id)
        if (
            turn is None
            or item.session_id != turn.session_id
            or item.competency_id != turn.primary_competency_id
            or item.competency_id not in basis
            or not item.novelty_family
            or item.start_offset < 0
            or item.end_offset <= item.start_offset
            or not math.isfinite(item.reliability)
            or not 0 < item.reliability <= 1
            or (item.turn_id, item.competency_id, item.novelty_family) not in aggregates
        ):
            continue
        snapshot = turn.rubric_snapshot or {}
        rubric = snapshot.get("rubric", [])
        if not isinstance(rubric, list) or not any(
            isinstance(c, dict) and c.get("id") == item.criterion_id for c in rubric
        ):
            continue
        vector = criterion_mapping(
            str(snapshot.get("version", "")), item.criterion_id, item.competency_id
        )
        if vector:
            families[(item.competency_id, item.novelty_family)] = vector
    return [families[key] for key in sorted(families)]


def experimental_diagnostics(
    basis: list[str], observations: list[dict[str, float]], *, compute_svd: bool = True
) -> dict[str, object]:
    """Separate from incumbent coverage and report interpretation."""
    vectors = [normalize_vector(vector) for vector in observations]
    result: dict[str, object] = {
        "version": EXPERIMENT_VERSION,
        "basis": basis,
        "vectors": vectors,
        "independent_observations": len(vectors),
        "weighting": "unit per independent family",
        "coverage": {key: sum(v.get(key, 0) ** 2 for v in vectors) for key in basis},
        "matrix_rank": None,
        "effective_rank": None,
        "singular_values": None,
        "poorly_observed_directions": None,
        "spectral_status": "not_requested",
        "directional_redundancy": sum(
            directional_redundancy(v, vectors[:i]) for i, v in enumerate(vectors) if i
        )
        / max(1, len(vectors) - 1),
    }
    if not compute_svd:
        return result
    try:
        import numpy as np
    except ImportError:
        result["spectral_status"] = "numpy_unavailable"
        return result
    matrix = np.array([[v.get(key, 0) for key in basis] for v in vectors], dtype=float)
    matrix = matrix.reshape((len(vectors), len(basis)))
    _, singular, right = np.linalg.svd(matrix, full_matrices=True)
    tolerance = (
        max(matrix.shape, default=0)
        * (float(singular[0]) if singular.size else 0)
        * np.finfo(float).eps
    )
    rank = int(sum(singular > tolerance))
    positive = [float(s) for s in singular if s > tolerance]
    total = sum(positive)
    result.update(
        {
            "matrix_rank": rank,
            "singular_values": singular.tolist(),
            "effective_rank": math.exp(-sum(s / total * math.log(s / total) for s in positive))
            if total
            else 0.0,
            "poorly_observed_directions": [
                {key: float(value) for key, value in zip(basis, vector, strict=True)}
                for vector in right[rank:]
            ],
            "spectral_status": "available",
        }
    )
    return result


def criterion_target(
    version: str, criteria: list[tuple[str, float, str]]
) -> CriterionTarget | None:
    """Low accepted score is a targeting signal, not proof of a technical deficit."""
    eligible = [
        (index, criterion_id, score, description)
        for index, (criterion_id, score, description) in enumerate(criteria)
        if version == "objectives.v1"
        and criterion_id in CRITERION_METHODS
        and math.isfinite(score)
        and 0 <= score < 0.45
    ]
    if not eligible:
        return None
    _, criterion_id, _, description = min(eligible, key=lambda item: (item[2], item[0]))
    return {
        "version": EXPERIMENT_VERSION,
        "criterion_id": criterion_id,
        "method": CRITERION_METHODS[criterion_id],
        "description": description[:500],
    }


def normalize_vector(vector: dict[str, float]) -> dict[str, float]:
    if any(not math.isfinite(value) or value < 0 for value in vector.values()):
        raise ValueError("Measurement weights must be finite and non-negative")
    norm = math.sqrt(sum(value * value for value in vector.values()))
    return {key: value / norm for key, value in vector.items() if value > 0} if norm else {}


def directional_redundancy(vector: dict[str, float], previous: list[dict[str, float]]) -> float:
    normalized = normalize_vector(vector)
    return max(
        (
            sum(value * normalize_vector(old).get(key, 0) for key, value in normalized.items())
            for old in previous
        ),
        default=0.0,
    )


def coverage_gain(
    vector: dict[str, float],
    importance: dict[str, float],
    uncertainty: dict[str, float],
    coverage: dict[str, float],
) -> float:
    return sum(
        weight * importance.get(key, 0) * uncertainty.get(key, 1) * (1 - coverage.get(key, 0))
        for key, weight in normalize_vector(vector).items()
    )


def measurement_summary(
    basis: list[str],
    turns: list[InterviewTurn],
    evidence: list[CompetencyEvidence],
    *,
    compute_svd: bool = True,
) -> dict[str, object]:
    """Only exact criterion-supported aggregates enter observed matrix/coverage.

    One family contributes its maximum strength, so repetition cannot inflate coverage.
    A capability for a secondary dimension without evidence contributes nothing.
    """
    by_turn = {turn.id: turn for turn in turns}
    strength: dict[str, dict[str, float]] = {key: {} for key in basis}
    observed: dict[str, dict[str, float]] = {}
    supported = {
        (item.turn_id, item.competency_id)
        for item in evidence
        if item.criterion_id != "aggregate" and item.end_offset > item.start_offset
    }
    for item in evidence:
        if (
            item.criterion_id != "aggregate"
            or item.competency_id not in strength
            or item.reliability <= 0
        ):
            continue
        if (item.turn_id, item.competency_id) not in supported:
            continue
        turn = by_turn.get(item.turn_id)
        if turn is None:
            continue
        raw = (turn.assessment_objective or {}).get(
            "measurement_vector", {turn.primary_competency_id: 1.0}
        )
        vector = (
            normalize_vector({str(k): float(v) for k, v in raw.items()})
            if isinstance(raw, dict)
            else {}
        )
        weight = vector.get(item.competency_id, 0)
        if not weight:
            continue
        # Asking at high difficulty is not demonstrating it. Weak evidence still
        # observes a direction but earns no demonstrated-depth bonus.
        depth = turn.difficulty if item.score >= 0.70 and item.reliability >= 0.65 else 0.0
        value = weight * item.reliability * (0.5 + 0.5 * depth)
        families = strength[item.competency_id]
        families[item.novelty_family] = max(families.get(item.novelty_family, 0), value)
        observed.setdefault(turn.id, {})[item.competency_id] = weight
    vectors = [normalize_vector(vector) for vector in observed.values()]
    coverage = {key: 1 - math.exp(-sum(families.values())) for key, families in strength.items()}
    matrix = [[vector.get(key, 0.0) for key in basis] for vector in vectors]
    rank: int | None = None
    effective_rank: float | None = None
    singular_values: list[float] | None = None
    if compute_svd:
        try:
            import numpy as np

            singular = (
                np.linalg.svd(np.array(matrix, dtype=float), compute_uv=False)
                if matrix
                else np.array([])
            )
            singular_values = [float(value) for value in singular]
            tolerance = (
                max(len(matrix), len(basis)) * float(singular[0]) * np.finfo(float).eps
                if singular.size
                else 0
            )
            rank = int(sum(value > tolerance for value in singular))
            positive = [float(value) for value in singular if value > tolerance]
            total = sum(positive)
            effective_rank = (
                math.exp(-sum((value / total) * math.log(value / total) for value in positive))
                if total
                else 0.0
            )
        except ImportError:
            pass  # Optional research metric; coverage needs only the standard library.
    return {
        "version": MEASUREMENT_VERSION,
        "basis": basis,
        "coverage": coverage,
        "measurement_matrix": matrix,
        "vectors": vectors,
        "matrix_rank": rank,
        "singular_values": singular_values,
        "effective_rank": effective_rank,
        "unobserved_directions": [key for key in basis if coverage[key] < 0.5],
        "interpretation": (
            "Assessment coverage, not mastery. Effective rank describes measurements, "
            "not candidate ability."
        ),
    }
