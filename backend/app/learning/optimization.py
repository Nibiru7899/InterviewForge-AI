"""Bounded exact bundle-union search. Offline shadow only; no live plan publication."""

import math
from dataclasses import dataclass
from time import perf_counter

from app.learning.catalog import EDGES, RESOURCES, Edge, Resource, nodes
from app.learning.planner import NEED, plan
from app.learning.schemas import Knowledge, LearningAction, PlanContent
from app.learning.transfer import CASES

VERSION = "learning-optimizer-shadow.v1"


@dataclass(frozen=True)
class Comparison:
    incumbent: PlanContent
    experimental: PlanContent
    metrics: dict[str, object]


def objective(
    actions: list[LearningAction],
    knowledge: list[Knowledge],
    importance: dict[str, float] | None = None,
) -> float:
    metadata = nodes()
    states = {k.topic_id: k.state for k in knowledge}
    # Count each supported priority once only when a complete reassessment bundle exists.
    covered = {a.topic_id for a in actions if a.kind == "planned_reassessment"}
    learning = sum(
        (importance or {}).get(t, float(metadata[t]["importance"])) * NEED[states[t]]
        for t in sorted(covered)
        if states.get(t) in {"supported_weakness", "demonstrated"}
    )
    diagnostic = {a.topic_id for a in actions if a.kind == "diagnostic"}
    return learning + sum(
        0.25
        * (importance or {}).get(t, float(metadata[t]["importance"]))
        * NEED[states.get(t, "not_assessed")]
        for t in sorted(diagnostic)
    )


def compare(
    role_id: str,
    knowledge: list[Knowledge],
    minutes: int,
    importance: dict[str, float] | None = None,
    *,
    resources: tuple[Resource, ...] = RESOURCES,
    edges: tuple[Edge, ...] = EDGES,
    completed_actions: set[str] | None = None,
    available_minutes: int | None = None,
    max_candidates: int = 12,
) -> Comparison:
    if not 1 <= max_candidates <= 12:
        raise ValueError("The shadow search supports at most 12 candidate bundles")
    if any(not math.isfinite(v) or v < 0 for v in (importance or {}).values()):
        raise ValueError("Planning importance must be finite and nonnegative")
    started = perf_counter()

    def make_plan(priority: tuple[str, ...] | None = None) -> PlanContent:
        return plan(
            role_id,
            knowledge,
            minutes,
            importance=importance,
            resources=resources,
            edges=edges,
            execution=True,
            completed_actions=completed_actions,
            available_minutes=available_minutes,
            _priority_topics=priority,
        )

    incumbent = make_plan()
    budget = minutes if available_minutes is None else available_minutes
    if not 0 <= budget <= minutes:
        raise ValueError("Invalid available weekly budget")
    completed = completed_actions or set()
    known = {k.topic_id: k for k in incumbent.knowledge}
    available_resources = {
        r.id
        for r in resources
        if r.available and r.review_status == "reviewed" and r.access == "free"
    }

    def feasible(actions: list[LearningAction]) -> bool:
        seen = set(completed)
        assessed_topics = {k.topic_id for k in incumbent.knowledge if k.state == "demonstrated"}
        if (
            sum(a.minutes for a in actions) > budget
            or sum(a.kind == "diagnostic" for a in actions) > 2
        ):
            return False
        for a in actions:
            if a.minutes <= 0 or not set(a.depends_on) <= seen:
                return False
            if a.resource_id and a.resource_id not in available_resources:
                return False
            if a.kind != "diagnostic" and any(
                e.kind == "hard"
                and e.dependent == a.topic_id
                and e.prerequisite not in assessed_topics
                for e in edges
            ):
                return False
            resource = next((r for r in resources if r.id == a.resource_id), None)
            if resource and not set(resource.prerequisites) <= assessed_topics:
                return False
            if a.kind == "planned_reassessment" and a.topic_id not in CASES:
                return False
            seen.add(a.id)
            if a.kind == "planned_reassessment":
                assessed_topics.add(a.topic_id)
        return True

    candidates = []
    for topic in sorted(known):
        content = make_plan((topic,))
        if content.actions and feasible(content.actions):
            candidates.append(content.actions)
    candidates.sort(
        key=lambda actions: (
            -objective(actions, incumbent.knowledge, importance),
            sum(a.minutes for a in actions),
            tuple(a.id for a in actions),
        )
    )
    total_candidates = len(candidates)
    candidates = candidates[:max_candidates]
    # Exact within this bounded pool; retain a feasible incumbent as an additional candidate.
    best = incumbent.actions if feasible(incumbent.actions) else []
    best_value = objective(best, incumbent.knowledge, importance)
    visited = 0

    def visit(index: int, selected: dict[str, LearningAction]) -> None:
        nonlocal best, best_value, visited
        visited += 1
        actions = list(selected.values())
        if not feasible(actions):
            return
        value = objective(actions, incumbent.knowledge, importance)
        key = (-value, sum(a.minutes for a in actions), tuple(a.id for a in actions))
        best_key = (-best_value, sum(a.minutes for a in best), tuple(a.id for a in best))
        if key < best_key:
            best, best_value = actions, value
        if index == len(candidates):
            return
        visit(index + 1, selected)
        merged = dict(selected)
        for action in candidates[index]:
            merged.setdefault(action.id, action)
        visit(index + 1, merged)

    visit(0, {})
    experimental = incumbent.model_copy(
        deep=True,
        update={
            "policy_version": VERSION,
            "actions": best,
            "estimated_minutes": sum(a.minutes for a in best),
            "limitations": [
                *incumbent.limitations,
                "Offline bounded planning proxy; no measured learning gain.",
                "Optimal only within the retained candidate pool; "
                "live reassessment freshness remains authoritative.",
            ],
        },
    )
    # Rebuild unmet priorities without retaining obsolete greedy budget claims.
    from app.learning.schemas import UnmetPriority

    selected_topics = {a.topic_id for a in best if a.kind == "planned_reassessment"}
    experimental.unmet = [
        UnmetPriority(topic_id=t, reason="Not covered by the bounded feasible selection")
        for t, k in sorted(known.items())
        if k.state == "supported_weakness" and t not in selected_topics
    ]
    return Comparison(
        incumbent,
        experimental,
        {
            "version": VERSION,
            "incumbent_objective": objective(incumbent.actions, incumbent.knowledge, importance),
            "experimental_objective": best_value,
            "incumbent_feasible": feasible(incumbent.actions),
            "experimental_feasible": feasible(best),
            "candidate_count": total_candidates,
            "searched_candidates": len(candidates),
            "visited_nodes": visited,
            "search_status": "exact_in_pool"
            if total_candidates <= max_candidates
            else "bounded_pool",
            "incumbent_priorities": len(
                {a.topic_id for a in incumbent.actions if a.kind == "planned_reassessment"}
            ),
            "experimental_priorities": len(selected_topics),
            "unused_minutes": budget - sum(a.minutes for a in best),
            "seconds": perf_counter() - started,
        },
    )
