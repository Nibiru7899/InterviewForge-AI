"""Select evidence objectives independently of the finite fallback question catalog."""

import re
from dataclasses import dataclass, replace
from difflib import SequenceMatcher
from hashlib import sha256

from app.assessment.measurement import (
    POLICY,
    coverage_gain,
    directional_redundancy,
    information_gains,
)
from app.assessment.project_dimensions import PROJECT_DIMENSIONS
from app.infrastructure.models import InterviewTurn, ResumeSpan, SessionCompetencyState
from app.interviews.quality import (
    EVIDENCE_ALIASES,
    ML_RELATION_TOPICS,
    empty_shell,
    has_technical_alignment,
    ml_relationship,
    ml_scenario_matches,
)
from app.roles.catalog import get_role
from app.roles.openings import OPENINGS
from app.roles.shared import SHARED_VERSION, concepts_for
from app.roles.topics import Topic

OBJECTIVE_VERSION = "objectives.v1"
METHODS = {
    "mechanism": ("Explain the mechanism", ("how", "explain", "walk", "happens", "flow")),
    "decision": (
        "Justify a decision and its alternatives",
        ("why", "choice", "choose", "decision", "alternative", "trade-off", "tradeoff"),
    ),
    "diagnosis": (
        "Diagnose a failure using observable evidence",
        ("failure", "fail", "debug", "diagnos", "error", "inspect", "incorrect", "wrong"),
    ),
    "validation": (
        "Validate an outcome and acknowledge limitations",
        ("validat", "test", "verif", "measur", "result", "metric", "evidence", "limit"),
    ),
}
SCENARIOS = ("normal_operation", "changed_constraints", "edge_case")


def tokens(text: str) -> set[str]:
    ignored = {
        "a",
        "an",
        "the",
        "for",
        "in",
        "of",
        "on",
        "and",
        "or",
        "to",
        "with",
        "your",
        "you",
        "how",
        "what",
        "why",
        "did",
        "do",
        "would",
        "could",
        "is",
        "it",
        "its",
        "this",
        "that",
        "explain",
        "describe",
        "project",
        "one",
        "which",
        "when",
        "was",
    }
    return {word for word in re.findall(r"[a-z0-9]+", text.casefold()) if word not in ignored}


def repeats(wording: str, previous: str) -> bool:
    def meaningful(value: str) -> str:
        # Generic fallback shells are not technical similarity. Preserve topic,
        # method and concrete scenario words; only remove known stock phrases.
        # Diagnostic prompts quote the same conflicting evidence by design.
        # Compare the requested probe, not that unavoidable quotation overlap.
        if "earlier" in value.casefold() and "later" in value.casefold():
            value = re.sub(r"'[^']+'", " ", value)
        for phrase in (
            "in a realistic implementation",
            "during normal operation",
            "under normal operation",
            "a hypothetical tenfold increase in workload",
            "a hypothetical edge case at a component boundary",
            "how does",
            "work in",
            "why would you choose one approach to",
            "over an alternative",
            "how would you diagnose a failure involving",
            "how would you test and verify",
        ):
            value = value.casefold().replace(phrase, " ")
        return " ".join(re.findall(r"[a-z0-9]+", value))

    normalized = " ".join(re.findall(r"[a-z0-9]+", wording.casefold()))
    old = " ".join(re.findall(r"[a-z0-9]+", previous.casefold()))
    meaningful_new, meaningful_old = meaningful(wording), meaningful(previous)
    left, right = tokens(meaningful_new), tokens(meaningful_old)
    overlap = len(left & right) / max(1, len(left | right))
    return (
        normalized == old
        or (
            bool(left & right)
            and SequenceMatcher(None, meaningful_new, meaningful_old).ratio() >= 0.82
        )
        or (len(left & right) >= 4 and overlap >= 0.75)
    )


def familiarity_for(
    topics: tuple[Topic, ...], spans: list[ResumeSpan], text: str
) -> dict[str, object]:
    result: dict[str, object] = {}
    for topic in topics:
        counts: dict[str, int] = {}
        excluded: set[str] = set()
        for span in spans:
            excerpt = text[span.start_offset : span.end_offset].casefold()
            count = 0
            for alias in topic.aliases:
                for match in re.finditer(
                    r"(?<!\w)" + re.escape(alias.casefold()) + r"(?!\w)", excerpt
                ):
                    # Scope exclusions to the local clause, not a whole resume.
                    before = re.split(r"[.;\n]|\bbut\b", excerpt[: match.start()])[-1]
                    before = " ".join(before.split()[-6:])
                    if re.search(r"\b(no|not|never|without|haven't|have not)\b", before):
                        excluded.add("NEGATED")
                    elif re.search(r"\b(learning|limited exposure|beginner|exploring)\b", before):
                        excluded.add("LIMITED_EXPOSURE")
                    else:
                        count += 1
            if count:
                counts[span.id] = count
        result[topic.id] = {
            "mentioned_in_resume": bool(counts),
            "mention_count": sum(counts.values()),
            "source_span_ids": list(counts),
            "familiarity_signal": 1.0 if counts else 0.0,
            "mention_status": "POSITIVE_MENTION"
            if counts
            else (
                "NEGATED"
                if "NEGATED" in excluded
                else "LIMITED_EXPOSURE"
                if excluded
                else "NOT_MENTIONED"
            ),
        }
    return result


@dataclass(frozen=True)
class Objective:
    competency_id: str
    topic: Topic
    method: str
    scenario: str
    difficulty: float
    intent: str
    project_ref: str | None
    job_target_depth: str | None = None

    @property
    def signature(self) -> str:
        value = "|".join(
            (
                self.competency_id,
                self.topic.id,
                self.method,
                self.scenario,
                self.project_ref or "role",
            )
        )
        return sha256(value.encode()).hexdigest()

    @property
    def evidence_family(self) -> str:
        return f"{self.topic.id}:{self.method}:{self.scenario}"

    def payload(self) -> dict[str, object]:
        return {
            "version": OBJECTIVE_VERSION,
            "competency_id": self.competency_id,
            "subtopic_id": self.topic.id,
            "subtopic": self.topic.name,
            "subtopic_version": self.topic.version,
            "evidence_objective": self.method,
            "expected_evidence": self.topic.evidence,
            "job_target_depth": self.job_target_depth,
            "shared_concepts": list(concepts_for(self.topic.id)),
            "shared_version": SHARED_VERSION,
            "semantic_depth_anchor": (
                "Recognition: a small concrete example; do not introduce advanced mechanisms."
                if self.difficulty < 0.30
                else "Mechanism: explain one basic mechanism on a concrete input."
                if self.difficulty < 0.50
                else "Application: apply the mechanism to a realistic bounded task."
                if self.difficulty < 0.70
                else "Diagnosis or trade-off: justify alternatives using failure evidence."
                if self.difficulty < 0.85
                else "Production edge case: reason about interacting constraints."
            ),
            "scenario": self.scenario,
            "difficulty": self.difficulty,
            "intent": self.intent,
            "project_ref": self.project_ref,
            "signature": self.signature,
            "evidence_family": self.evidence_family,
            "measurement_version": "measurement.v1",
            "measurement_vector": {self.competency_id: 1.0},
        }


def topics_for_session(role_id: str | None) -> dict[str, tuple[Topic, ...]]:
    role = get_role(role_id) if role_id else None
    if role:
        return {item.id: item.subtopics for item in role.competencies}
    return {
        item.id: (
            Topic(f"{item.id}.understanding", item.name, (item.name.casefold(),), item.definition),
        )
        for item in PROJECT_DIMENSIONS
    }


def select_objective(
    role_id: str | None,
    states: list[SessionCompetencyState],
    history: list[InterviewTurn],
    project_ref: str | None,
    preferred_id: str | None,
    intent: str,
    difficulty: float | None,
    policy: str,
    project_topic_ids: set[str] | None = None,
    measurement: dict[str, object] | None = None,
    planner_order: list[str] | None = None,
    reviewed_opening: bool = False,
    context_anchors: list[dict[str, object]] | None = None,
    context_policy: str = "incumbent",
    remaining_questions: int | None = None,
    required_topic_ids: set[str] | None = None,
    focused_competency_id: str | None = None,
    job_target_depths: dict[str, object] | None = None,
    focused_topic_id: str | None = None,
    prior_prerequisites_met: bool = False,
    shadow_result: dict[str, object] | None = None,
    criterion_method: str | None = None,
) -> tuple[Objective | None, dict[str, float], dict[str, str]]:
    definitions = topics_for_session(role_id)
    if remaining_questions is not None and remaining_questions <= 0:
        return None, {}, {"budget": "question_budget_exhausted"}
    role = get_role(role_id) if role_id else None
    prerequisites = {item.id: item.prerequisites for item in role.competencies} if role else {}
    by_id = {state.competency_id: state for state in states}
    # A proposed deeper probe cannot bypass an unproven supporting concept.
    if (
        preferred_id
        and intent in {"increase_difficulty", "deepen", "project_probe"}
        and not (focused_topic_id and prior_prerequisites_met)
    ):
        unmet = [
            key
            for key in prerequisites.get(preferred_id, ())
            if key in by_id
            and not (
                by_id[key].evidence_count
                and by_id[key].mastery >= 0.60
                and by_id[key].uncertainty <= 0.65
            )
        ]
        if unmet:
            preferred_id, difficulty, intent = unmet[0], 0.35, "prerequisite_check"
    used = {turn.question_signature for turn in history if turn.question_signature}
    candidates: list[tuple[Objective, float, bool]] = []
    exclusions: dict[str, str] = {}
    current_history = (
        [turn for turn in history if turn.session_id == states[0].session_id] if states else []
    )
    used_probes = {
        (
            (turn.assessment_objective or {}).get("subtopic_id"),
            (turn.assessment_objective or {}).get("evidence_objective"),
        )
        for turn in current_history
    }
    latest_context = {str(a["topic_id"]): a for a in context_anchors or [] if a.get("source_valid")}
    recent_sequence = max((t.sequence or 0 for t in current_history), default=0)
    for state in states:
        if state.completed and not state.contradiction_count and not focused_topic_id:
            exclusions[state.competency_id] = "sufficient_evidence"
            continue
        prerequisites_met = all(
            key in by_id
            and by_id[key].evidence_count
            and by_id[key].mastery >= 0.60
            and by_id[key].uncertainty <= 0.65
            for key in prerequisites.get(state.competency_id, ())
        )
        if focused_topic_id and prior_prerequisites_met:
            prerequisites_met = True
        depth = (
            difficulty
            if state.competency_id == preferred_id and difficulty is not None
            else (
                0.80
                if state.mastery >= 0.70 and state.uncertainty <= 0.40
                else 0.55
                if state.mastery >= 0.60 and state.independent_evidence_count >= 2
                else 0.25
                if state.evidence_count and state.mastery < 0.45
                else 0.35
            )
        )
        if not prerequisites_met:
            depth = min(depth, 0.35)
        for topic in definitions.get(state.competency_id, ()):
            target_depth = str((job_target_depths or {}).get(topic.id, "")) or None
            topic_depth = min(
                depth, {"mechanism": 0.4, "application": 0.65}.get(target_depth or "", 1.0)
            )
            signal = state.familiarity.get(topic.id, {}) if state.familiarity else {}
            mentioned = isinstance(signal, dict) and bool(signal.get("mentioned_in_resume"))
            anchor = latest_context.get(topic.id)
            if anchor:
                if anchor.get("stance") == "denied":
                    mentioned = False
                elif (
                    anchor.get("probe_eligible")
                    and recent_sequence - int(str(anchor["sequence"])) <= 3
                ):
                    mentioned = True
            for method in METHODS:
                # The offline catalog has one concrete probe per topic/method.
                # A different scenario label cannot make that same probe fresh.
                targeted_revisit = (
                    intent == "verify_gap"
                    and criterion_method == method
                    and bool(current_history)
                    and current_history[-1].question_intent not in {"verify_gap", "verify_claim"}
                    and (current_history[-1].assessment_objective or {}).get("subtopic_id")
                    == topic.id
                )
                if (topic.id, method) in used_probes and not targeted_revisit:
                    exclusions[f"{topic.id}:{method}"] = "evidence_probe_already_asked"
                    continue
                if not prerequisites_met and method != "mechanism":
                    exclusions[f"{topic.id}:{method}"] = "prerequisite_evidence_needed"
                    continue
                for scenario in SCENARIOS:
                    objective = Objective(
                        state.competency_id,
                        topic,
                        method,
                        scenario,
                        topic_depth,
                        intent,
                        project_ref
                        if project_topic_ids is None or topic.id in project_topic_ids
                        else None,
                        target_depth,
                    )
                    if objective.signature in used:
                        continue
                    # Today's topic coverage controls assessment, not the volume of old sessions.
                    topic_count = sum(
                        (turn.assessment_objective or {}).get("subtopic_id") == topic.id
                        for turn in current_history
                    )
                    need = state.role_importance * state.uncertainty / (1 + topic_count)
                    candidates.append((objective, need, mentioned))
    if focused_competency_id:
        candidates = [item for item in candidates if item[0].competency_id == focused_competency_id]
    if focused_topic_id:
        candidates = [item for item in candidates if item[0].topic.id == focused_topic_id]
    if not candidates:
        return None, {}, exclusions
    if (
        reviewed_opening
        and role_id in OPENINGS
        and not current_history
        and not project_ref
        and not preferred_id
    ):
        opening_id = OPENINGS[role_id][0]
        opening = [
            item
            for item in candidates
            if item[0].topic.id == opening_id
            and item[0].method == "mechanism"
            and item[0].scenario == "normal_operation"
        ]
        if opening:
            obj, _, _ = opening[0]
            return (
                replace(obj, difficulty=0.35, intent="diagnostic_opening"),
                {
                    "reviewed_opening": 1.0,
                    "role_importance_snapshot": by_id[obj.competency_id].role_importance,
                    "uncertainty_snapshot": by_id[obj.competency_id].uncertainty,
                    "independent_evidence_snapshot": 0.0,
                    "target_difficulty_snapshot": 0.35,
                },
                exclusions,
            )
    if project_topic_ids and not current_history:
        grounded = [item for item in candidates if item[0].topic.id in project_topic_ids]
        if grounded:
            candidates = grounded
    # Reserve space for important untouched areas before preferences can consume it.
    asked_competencies = {t.primary_competency_id for t in current_history}
    asked_topics = {(t.assessment_objective or {}).get("subtopic_id") for t in current_history}
    uncovered = {
        s.competency_id
        for s in states
        if s.role_importance >= 0.85
        and s.competency_id not in asked_competencies
        and (not focused_competency_id or s.competency_id == focused_competency_id)
    }
    required_unasked = (required_topic_ids or set()) - asked_topics
    consecutive = 0
    if current_history:
        last_competency = current_history[-1].primary_competency_id
        for previous_turn in reversed(current_history):
            if previous_turn.primary_competency_id != last_competency:
                break
            consecutive += 1
    bounded = remaining_questions is not None
    diagnostic_depth = 0
    for previous_turn in reversed(current_history):
        if previous_turn.question_intent != "resolve_contradiction":
            break
        diagnostic_depth += 1
    follow_up_limit = (
        diagnostic_depth >= 2 if intent == "resolve_contradiction" else consecutive >= 3
    )
    breadth_guard = (
        remaining_questions is not None
        and bool(uncovered or required_unasked)
        and (remaining_questions <= len(uncovered) + len(required_unasked) or consecutive >= 3)
    )
    if breadth_guard:
        breadth = [
            item
            for item in candidates
            if item[0].competency_id in uncovered or item[0].topic.id in required_unasked
        ]
        if breadth and intent != "resolve_contradiction":
            candidates, preferred_id, intent = breadth, None, "breadth_diagnostic"
    if bounded and follow_up_limit:
        alternatives = [
            item
            for item in candidates
            if item[0].competency_id != current_history[-1].primary_competency_id
        ]
        if alternatives:
            candidates, preferred_id, intent = alternatives, None, "switch_competency"
        else:
            other_topics = [
                item
                for item in candidates
                if item[0].topic.id
                != (current_history[-1].assessment_objective or {}).get("subtopic_id")
            ]
            if other_topics:
                candidates = other_topics
            preferred_id, intent = None, "switch_competency"
    if intent in {"breadth_diagnostic", "switch_competency"} and bounded:
        candidates = [(replace(obj, intent=intent), need, known) for obj, need, known in candidates]
    if preferred_id:
        preferred = [item for item in candidates if item[0].competency_id == preferred_id]
        if preferred:
            candidates = preferred
    if (
        intent
        in {"verify_gap", "resolve_contradiction", "increase_difficulty", "deepen", "project_probe"}
        and current_history
    ):
        last = current_history[-1].assessment_objective or {}
        same_topic = [item for item in candidates if item[0].topic.id == last.get("subtopic_id")]
        if same_topic:
            candidates = same_topic
        desired = (
            "diagnosis"
            if intent == "resolve_contradiction"
            else "mechanism"
            if intent == "verify_gap"
            else "decision"
        )
        if criterion_method in METHODS and intent != "resolve_contradiction":
            desired = criterion_method
        matching = [item for item in candidates if item[0].method == desired]
        if matching:
            candidates = matching
    masses = {True: 0.0, False: 0.0}
    # Measure each remaining topic once; multiple available scenarios do not inflate a group.
    needs = {(obj.topic.id, mentioned): need for obj, need, mentioned in candidates}
    for (_, mentioned), need in needs.items():
        masses[mentioned] += need
    preference = {"incumbent": 0.7, "none": 0.5, "50/50": 0.5, "70/30": 0.7, "80/20": 0.8}.get(
        context_policy, 0.7
    )
    meaningful_context = masses[True] > 0 and masses[False] > 0
    if not meaningful_context:
        preference = 0.5
    other_preference = round(1 - preference, 2)
    weighted_total = preference * masses[True] + other_preference * masses[False]
    group_share = {
        True: preference * masses[True] / weighted_total if weighted_total else 0.5,
        False: other_preference * masses[False] / weighted_total if weighted_total else 0.5,
    }
    if not role:
        group_share = {True: 1.0, False: 1.0}
    scored: list[tuple[float, Objective, dict[str, float]]] = []
    best_need = max(n for _, n, _ in candidates)
    for obj, need, mentioned in candidates:
        state = by_id[obj.competency_id]
        if policy == "fixed":
            utility = 1.0
        elif policy == "legacy_heuristic":
            utility = state.role_importance - abs(state.mastery - obj.difficulty)
        else:
            utility = group_share[mentioned] * need / max(masses[mentioned], 0.001)
            if context_policy != "incumbent":
                # Preference only among similarly informative objectives, capped at 12%.
                useful = need >= 0.8 * best_need
                utility = need * (1 + (preference - 0.5) * 0.4 * mentioned * useful)
        gain, redundancy, planner_bonus = 0.0, 0.0, 0.0
        if policy == "optimized_adaptive" and measurement:
            coverage = measurement.get("coverage", {})
            vectors = measurement.get("vectors", [])
            if isinstance(coverage, dict) and isinstance(vectors, list):
                vector = {obj.competency_id: 1.0}
                gain = coverage_gain(
                    vector,
                    {s.competency_id: s.role_importance for s in states},
                    {s.competency_id: s.uncertainty for s in states},
                    coverage,
                )
                redundancy = directional_redundancy(vector, vectors)
                utility *= (
                    1 + POLICY.coverage_gain_weight * gain - POLICY.redundancy_weight * redundancy
                )
        if policy == "optimized_adaptive" and planner_order and obj.competency_id in planner_order:
            # At most 5%, after prerequisites/follow-up constraints and 70/30 allocation.
            planner_bonus = 0.05 * (
                1 - planner_order.index(obj.competency_id) / max(1, len(planner_order))
            )
            utility *= 1 + planner_bonus
        breakdown = {
            "evidence_need": need,
            "group_share": group_share[mentioned],
            "utility": utility,
            "coverage_gain": gain,
            "directional_redundancy": redundancy,
            "measurement_policy_version": 1.0,
            "planner_bonus": planner_bonus,
            "mentioned_group_share": group_share[True],
            "unmentioned_group_share": group_share[False],
            # Audit snapshot only: these are not extra utility terms.
            "role_importance_snapshot": state.role_importance,
            "uncertainty_snapshot": state.uncertainty,
            "independent_evidence_snapshot": float(state.independent_evidence_count or 0),
            "target_difficulty_snapshot": obj.difficulty,
            "resume_familiarity_snapshot": float(mentioned),
            "candidate_context_snapshot": float(obj.topic.id in latest_context),
            "conditional_preference": preference,
            "familiarity_active": float(meaningful_context and context_policy != "none"),
            "breadth_guard": float(breadth_guard),
            "follow_up_depth": float(consecutive),
            "contradiction_probe_depth": float(diagnostic_depth),
        }
        scored.append((utility, obj, breakdown))
    return _select_scored(scored, exclusions, measurement, shadow_result)


def _select_scored(
    scored: list[tuple[float, Objective, dict[str, float]]],
    exclusions: dict[str, str],
    measurement: dict[str, object] | None,
    shadow_result: dict[str, object] | None,
) -> tuple[Objective, dict[str, float], dict[str, str]]:
    """Both policies see exactly the same post-guard candidates. Always return incumbent."""
    # Stable tie breaking: new subtopics before alternative scenarios, then method order.
    selected = sorted(
        scored,
        key=lambda item: (
            -item[0],
            item[1].topic.id,
            SCENARIOS.index(item[1].scenario),
            list(METHODS).index(item[1].method),
        ),
    )[0]
    if shadow_result is not None:
        from time import perf_counter

        started = perf_counter()
        shadow_result.clear()
        try:
            experimental = (measurement or {}).get("experimental", {})
            if not isinstance(experimental, dict):
                raise ValueError("Missing experimental observations")
            basis, vectors = experimental.get("basis"), experimental.get("vectors")
            if not isinstance(basis, list) or not isinstance(vectors, list):
                raise ValueError("Missing experimental observations")
            gains = information_gains(
                basis, vectors, [{o.competency_id: 1.0} for _, o, _ in scored]
            )
            index = min(
                range(len(scored)), key=lambda i: (-gains[i], -scored[i][0], scored[i][1].signature)
            )
            incumbent_index = next(i for i, item in enumerate(scored) if item[1] == selected[1])
            changed = scored[index][1].signature != selected[1].signature
            shadow_result.update(
                {
                    "version": "d-optimal-shadow.v1",
                    "status": "ok",
                    "incumbent": selected[1].signature,
                    "selected": scored[index][1].signature,
                    "eligible": [o.signature for _, o, _ in scored],
                    "selected_competency": scored[index][1].competency_id,
                    "selected_payload": scored[index][1].payload(),
                    "changed": changed,
                    "gain": gains[index],
                    "incumbent_gain": gains[incumbent_index],
                }
            )
            selected[2].update(
                {
                    "shadow_changed": float(changed),
                    "shadow_gain": gains[index],
                    "shadow_incumbent_gain": gains[incumbent_index],
                }
            )
        except (ValueError, TypeError, ArithmeticError):
            shadow_result.update({"version": "d-optimal-shadow.v1", "status": "incumbent_fallback"})
            selected[2]["shadow_failed"] = 1.0
        shadow_result["seconds"] = perf_counter() - started
    return selected[1], selected[2], exclusions


_BROAD_TERMS = {"api", "python", "ml", "model", "data", "linux", "cloud"}


def _topic_terms(objective: Objective, *, broad: bool) -> tuple[str, ...]:
    """Topic-name words usable as evidence. One- and two-letter fragments such as the
    "i" and "o" of "I/O" would match almost any wording, so they prove nothing."""
    words = tokens(objective.topic.name)
    chosen = words if broad else words - _BROAD_TERMS
    return tuple(sorted(word for word in chosen if len(word) > 2))


def _mentions(term: str, lowered: str) -> bool:
    # Word-prefix match with a trailing plural "s" tolerated ("process" and "processes").
    return re.search(r"(?<![a-z0-9])" + re.escape(term.rstrip("s")), lowered) is not None


def validate_objective(wording: str, objective: Objective, project_name: str | None) -> list[str]:
    lowered = wording.casefold()
    failures: list[str] = []
    if empty_shell(wording, objective.topic.name, allow_definition=objective.difficulty < 0.30):
        failures.append("empty_technical_probe")
    if project_name:
        if project_name.casefold() not in lowered:
            failures.append("missing_selected_project")
        # Project dimensions require an observable dimension-specific probe.
        dimension_terms = {
            "project.ownership": ("personally", "responsib", "contribut", "owned", "your work"),
            "project.architecture": (
                "flow",
                "component",
                "boundary",
                "interface",
                "architecture",
                "request",
            ),
            "project.technical-depth": (
                "implement",
                "intern",
                "execution",
                "technology",
                "mechanism",
            ),
            "project.decisions": ("choice", "decis", "alternative", "trade", "why"),
            "project.debugging": ("fail", "debug", "defect", "error", "diagnos"),
            "project.validation": ("test", "validat", "result", "metric", "measur", "verif"),
        }
        terms = dimension_terms.get(objective.competency_id, ())
        if not terms:
            # Combined mode must test its role subtopic, not merely mention the project.
            terms = _topic_terms(objective, broad=False)
    else:
        # Broad resume aliases (e.g. "API" or "Python") alone do not prove a
        # question tests this subtopic. Require its specific name or an evidence term.
        terms = _topic_terms(objective, broad=False) or _topic_terms(objective, broad=True)
    evidence_terms = EVIDENCE_ALIASES.get(objective.topic.id, ())
    if objective.topic.id in ML_RELATION_TOPICS:
        if not ml_relationship(wording, objective.topic.id):
            failures.append("does_not_test_selected_subtopic")
        if not ml_scenario_matches(wording, objective.scenario):
            failures.append("does_not_test_selected_scenario")
    elif (
        terms
        and not any(term in lowered for term in evidence_terms)
        and not any(_mentions(term, lowered) for term in terms)
        and not has_technical_alignment(wording, objective.topic.id)
    ):
        failures.append("does_not_test_selected_subtopic")
    if objective.topic.id == "devops.linux.permissions" and objective.difficulty < 0.50:
        if any(term in lowered for term in ("capabilities", "selinux", "apparmor", "namespace")):
            failures.append("exceeds_basic_permissions_depth")
    # Natural alternatives need not use one prescribed verb. These evidence
    # families remain hints, while obvious unrelated probes still fail locally.
    alternatives = {
        "mechanism": (
            "trace",
            "sequence",
            "walk",
            "describe",
            "what happens",
            "what determines",
            "what should",
            "what role",
            "what does",
            "where",
            "when",
            "which",
            "why",
        ),
        "decision": (
            "justify",
            "trade",
            "select",
            "prefer",
            "instead",
            "versus",
            "decid",
            "pick",
            "rather than",
        ),
        "diagnosis": (
            "investigat",
            "isolate",
            "locate",
            "trace",
            "distinguish",
            "separate",
            "determine",
            "observ",
            "examine",
            "cause",
            "symptom",
            "signal",
            "look at",
            "narrow",
        ),
        "validation": (
            "how would you know",
            "how would you tell",
            "demonstrat",
            "confirm",
            "establish",
            "experiment",
            "compare",
            "check",
            "assert",
            "prove",
            "falsif",
            "postcondition",
        ),
    }
    if not any(
        term in lowered for term in (*METHODS[objective.method][1], *alternatives[objective.method])
    ):
        failures.append("does_not_test_evidence_objective")
    probes = ("how", "why", "which", "what", "walk", "describe", "explain")
    if not any(term in lowered for term in probes) or len(tokens(wording)) < 5:
        failures.append("not_an_observable_evidence_probe")
    return failures
