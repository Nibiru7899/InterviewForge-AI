"""Pure weekly bundle selection. Priority values are policy, not learning gains."""

from app.learning.catalog import EDGES, POLICY, RESOURCES, VERSION, Edge, Resource, nodes
from app.learning.exercises import EXERCISES
from app.learning.schemas import Knowledge, LearningAction, PlanContent, UnmetPriority
from app.roles.catalog import get_role

NEED = {
    "supported_weakness": 5,
    "contradictory": 4,
    "evaluation_unavailable": 3,
    "insufficient_evidence": 3,
    "not_assessed": 2,
    "demonstrated": 1,
}


def plan(
    role_id: str,
    knowledge: list[Knowledge],
    minutes: int,
    importance: dict[str, float] | None = None,
    practiced_topics: set[str] | None = None,
    resources: tuple[Resource, ...] = RESOURCES,
    edges: tuple[Edge, ...] = EDGES,
    execution: bool = False,
    completed_actions: set[str] | None = None,
    available_minutes: int | None = None,
    *,
    _priority_topics: tuple[str, ...] | None = None,
) -> PlanContent:
    role = get_role(role_id)
    if role is None or not 15 <= minutes <= 2400:
        raise ValueError("Invalid role or weekly budget")
    metadata = nodes()
    states = {k.topic_id: k for k in knowledge}
    topic_ids = [t.id for c in role.competencies for t in c.subtopics]
    for topic_id in topic_ids:
        states.setdefault(
            topic_id,
            Knowledge(topic_id=topic_id, state="not_assessed", source_status="not_assessed"),
        )
    selected: dict[str, LearningAction] = {}
    unmet: list[UnmetPriority] = []
    remaining = minutes if available_minutes is None else available_minutes
    initial_remaining = remaining
    diagnostic_count = 0

    def rank(topic_id: str) -> tuple[float, int, int, int, int, int, str]:
        available = [
            r
            for r in resources
            if topic_id in r.topic_ids
            and r.available
            and r.access == "free"
            and r.review_status == "reviewed"
        ]
        return (
            -(importance or {}).get(topic_id, float(metadata[topic_id]["importance"]))
            * (NEED[states[topic_id].state] if execution else 1),
            -NEED[states[topic_id].state],
            -sum(e.prerequisite == topic_id and e.kind == "hard" for e in edges),
            -int(states[topic_id].state != "demonstrated"),
            -sum(
                e.dependent == topic_id
                and e.kind == "soft"
                and states[e.prerequisite].state == "demonstrated"
                for e in edges
            ),
            -max((r.quality for r in available), default=0),
            topic_id,
        )

    def action(
        topic: str,
        kind: str,
        duration: int,
        reason: str,
        dependency: str | None = None,
        resource: Resource | None = None,
    ) -> LearningAction:
        name = str(metadata[topic]["name"])
        evidence_goal = str(metadata[topic]["evidence"])
        instructions = {
            "diagnostic": f"Start a targeted diagnostic for {name} without references. "
            f"Explain a concrete example: {evidence_goal} Record what you cannot justify. "
            "Only validated assessment evidence can affect recommendations.",
            "foundation": f"Read the linked material for {name}. Explain the mechanism and "
            f"one failure case in your own words. Goal: {evidence_goal}",
            "remediation": f"Use the linked material to revisit the supported reasoning gap. "
            f"Write a corrected explanation and counterexample. Goal: {evidence_goal}",
            "exercise": f"Build a small local example for {name} using synthetic data. "
            f"Include a failing case, a correction and a repeatable check. {evidence_goal}",
            "advanced": f"Compare two approaches to {name} under a changed constraint. "
            f"Measure or reason about the trade-off and a failure case. {evidence_goal}",
            "planned_reassessment": f"Start an independent {name} reassessment with a fresh "
            "scenario after its prerequisites are complete, when a reviewed assessment is "
            "available for this topic. Accepted finalized evidence triggers replanning; "
            "self-reported study completion is not evidence of mastery.",
        }
        if kind == "exercise" and topic in EXERCISES:
            instructions[kind] = EXERCISES[topic] + " Record the result; this practice is unscored."
        return LearningAction(
            id=f"{topic}:{kind}",
            topic_id=topic,
            kind=kind,  # type: ignore[arg-type]
            title=f"{kind.replace('_', ' ').capitalize()}: {name}",
            instructions=instructions[kind],
            minutes=duration,
            depends_on=[dependency] if dependency else [],
            reason=reason,
            evidence_ids=states[topic].evidence_ids,
            resource_id=resource.id if resource else None,
            resource_url=resource.url if resource else None,
            resource_title=resource.title if resource else None,
            signup_required=resource.signup_required if resource else False,
        )

    def bundle(topic: str, path: tuple[str, ...] = ()) -> tuple[list[LearningAction], bool]:
        if topic in path:
            raise ValueError("Prerequisite cycle")
        if f"{topic}:planned_reassessment" in selected:
            return [], True
        state = states[topic]
        if state.state not in {"supported_weakness", "demonstrated"}:
            reason = f"{state.state.replace('_', ' ')}; diagnose before inferring a deficit."
            return [action(topic, "diagnostic", 15, reason)], False
        result: list[LearningAction] = []
        dependencies: list[str] = []
        blocked = False
        for edge in sorted(edges, key=lambda e: (e.prerequisite, e.dependent)):
            if edge.dependent != topic or edge.kind != "hard":
                continue
            prerequisite = edge.prerequisite
            if states[prerequisite].state == "demonstrated":
                continue
            preparation, can_prepare = bundle(prerequisite, (*path, topic))
            result.extend(preparation)
            if can_prepare and preparation:
                dependencies.append(preparation[-1].id)
            if not can_prepare:
                blocked = True
                unmet.append(
                    UnmetPriority(
                        topic_id=topic,
                        reason="Conditional preview: diagnose hard prerequisite before scheduling "
                        "dependent learning, exercise and future reassessment.",
                        prerequisite_path=[*path, topic, prerequisite],
                    )
                )
        if blocked:
            return result, False
        choices = sorted(
            (
                r
                for r in resources
                if topic in r.topic_ids
                and r.available
                and r.review_status == "reviewed"
                and r.access == "free"
            ),
            key=lambda r: (-r.quality, r.id),
        )
        if not choices and state.state != "demonstrated":
            unmet.append(
                UnmetPriority(topic_id=topic, reason="No available reviewed free resource")
            )
            return [], False
        # Advanced application is executable without unrelated reading prerequisites.
        resource = choices[0] if choices and state.state != "demonstrated" else None
        for prerequisite in resource.prerequisites if resource else ():
            if states[prerequisite].state != "demonstrated":
                preparation, _ = bundle(prerequisite, (*path, topic))
                result.extend(preparation)
                unmet.append(
                    UnmetPriority(
                        topic_id=topic,
                        reason="Resource prerequisite requires verification",
                        prerequisite_path=[topic, prerequisite],
                    )
                )
                return result, False
        if state.state == "demonstrated":
            first = action(
                topic, "advanced", 40, "Demonstrated foundations; skip redundant beginner material."
            )
        else:
            assert resource is not None
            first = action(
                topic,
                "foundation" if path else "remediation",
                resource.minutes,
                "Supported assessment evidence; preparation is not proof of mastery.",
                resource=resource,
            )
        first.depends_on = dependencies
        soft = [
            e.prerequisite
            for e in edges
            if e.kind == "soft"
            and e.dependent == topic
            and states[e.prerequisite].state != "demonstrated"
        ]
        if soft:
            first.reason += " Optional background: " + ", ".join(soft) + "."
        result.append(first)
        previous = first.id
        if state.state != "demonstrated" and topic not in (practiced_topics or set()):
            exercise = action(
                topic, "exercise", 30, "Apply the correction; practice remains unscored.", previous
            )
            result.append(exercise)
            previous = exercise.id
        result.append(
            action(
                topic,
                "planned_reassessment",
                15,
                "Future independent verification; no ability gain assumed.",
                previous,
            )
        )
        return result, True

    for topic in sorted(topic_ids, key=rank):
        if _priority_topics is not None and topic not in _priority_topics:
            continue
        candidates, _ = bundle(topic)
        unique = {
            a.id: a
            for a in candidates
            if a.id not in selected and a.id not in (completed_actions or set())
        }
        if (
            execution
            and diagnostic_count + sum(a.kind == "diagnostic" for a in unique.values()) > 2
        ):
            unmet.append(
                UnmetPriority(
                    topic_id=topic,
                    reason="Deferred: this week already contains two focused diagnostics",
                )
            )
            continue
        cost = sum(a.minutes for a in unique.values())
        if cost > remaining:
            unmet.append(
                UnmetPriority(topic_id=topic, reason="Complete bundle exceeds weekly budget")
            )
            continue
        selected.update(unique)
        diagnostic_count += sum(a.kind == "diagnostic" for a in unique.values())
        remaining -= cost
    # Recursive bundles insert dependencies first. Check rather than silently reorder bugs.
    seen: set[str] = set(completed_actions or set())
    for item in selected.values():
        if not set(item.depends_on) <= seen:
            raise ValueError("Impossible prerequisite ordering")
        seen.add(item.id)
    return PlanContent(
        role_id=role_id,
        weekly_minutes=minutes,
        estimated_minutes=initial_remaining - remaining,
        policy_version=POLICY,
        catalog_version=VERSION,
        knowledge=[states[t] for t in topic_ids],
        actions=list(selected.values()),
        unmet=list({(u.topic_id, u.reason, tuple(u.prerequisite_path)): u for u in unmet}.values()),
        limitations=[
            "Recommendations inherit the selected assessment's evidence limitations.",
            "Durations are editorial estimates, not measured learning gains.",
            "Practice and self-reported study completion are unscored. Targeted diagnostics "
            "and independent reassessments use validated assessment evidence when available; "
            "accepted finalized evidence can trigger replanning.",
            "Upstream semantic assessment quality remains independently unverified.",
        ],
    )
