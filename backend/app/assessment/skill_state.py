from dataclasses import dataclass, field


def _bounded(value: float) -> float:
    return max(0.0, min(1.0, value))


@dataclass
class SkillState:
    competency_id: str
    importance: float
    mastery: float = 0.5
    uncertainty: float = 1.0
    evidence_count: int = 0
    independent_evidence_count: int = 0
    contradiction_count: int = 0
    novelty_families: set[str] = field(default_factory=set)
    recent_scores: list[float] = field(default_factory=list)

    def apply_evidence(self, score: float, reliability: float, novelty_family: str) -> None:
        score = _bounded(score)
        reliability = _bounded(reliability)
        prior = self.mastery
        # A sharp drop after a strong answer conflicts with it. A sharp rise after a weak
        # one is improvement or a clarification, not a contradiction.
        new_contradiction = bool(self.recent_scores and self.recent_scores[-1] - score >= 0.55)
        if new_contradiction:
            self.contradiction_count += 1
        # Reliable evidence moves the neutral prior gradually; resume claims never call this method.
        learning_rate = 0.30 * reliability
        self.mastery = _bounded(prior + (score - prior) * learning_rate)
        self.evidence_count += 1
        is_independent = novelty_family not in self.novelty_families
        if is_independent:
            self.novelty_families.add(novelty_family)
            self.independent_evidence_count += 1
            self.uncertainty = _bounded(self.uncertainty * (1.0 - 0.50 * reliability))
        else:
            self.uncertainty = _bounded(self.uncertainty * (1.0 - 0.12 * reliability))
        if new_contradiction:
            self.uncertainty = _bounded(self.uncertainty + 0.15)
        self.recent_scores.append(score)
