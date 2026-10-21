"""Authored offline fault injection. Never a hosted or independent quality benchmark."""

import hashlib
import json
from dataclasses import asdict, replace
from pathlib import Path
from typing import Any, cast

from pydantic import BaseModel, TypeAdapter
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.agents import services
from app.agents.contracts import (
    CandidateProfileOutput,
    ConflictResolution,
    CriterionEvaluation,
    EvaluatorOutput,
    InterviewBlueprintOutput,
    ProfileProject,
    ReportOutput,
    ReportSection,
)
from app.agents.deepseek import AgentRole, InvocationResult
from app.application.contradictions import reconcile_evidence
from app.application.interviews import (
    _apply_evaluation,
    _fallback_blueprint,
    _normalize_evaluation,
    _objective_question,
    _valid_evaluation,
    _validate_blueprint,
)
from app.application.profiles import grounded_profile
from app.application.reports import _fallback_narrative, _validated_report_narrative, ensure_report
from app.assessment.objectives import Objective
from app.assessment.questions import QuestionDefinition
from app.infrastructure.crypto import encrypt_text
from app.infrastructure.models import (
    AssessmentSession,
    CompetencyEvidence,
    EvidenceContradiction,
    InterviewTurn,
    SessionCompetencyState,
    User,
    now,
)
from app.learning.evidence import project
from app.learning.planner import plan
from app.roles.catalog import get_active_roles, get_role

ROOT = Path(__file__).resolve().parents[3] / "docs/verification/stage8a"


def cases() -> list[dict[str, Any]]:
    manifest = json.loads((ROOT / "datasets/manifest.json").read_text(encoding="utf-8"))
    for name, digest in manifest["files"].items():
        assert hashlib.sha256((ROOT / "datasets" / name).read_bytes()).hexdigest() == digest
    result: list[dict[str, Any]] = json.loads(
        (ROOT / "datasets/evaluator.json").read_text(encoding="utf-8")
    )
    return result


def evaluation(
    question: QuestionDefinition, answer: str, scores: list[float], reliability: float = 1.0
) -> EvaluatorOutput:
    return EvaluatorOutput(
        criteria=[
            CriterionEvaluation(
                criterion_id=criterion.id,
                score=score,
                start_offset=0,
                end_offset=len(answer),
                quote=answer,
            )
            for criterion, score in zip(question.rubric, scores, strict=True)
        ],
        reliability=reliability,
    )


def evaluator_controls() -> dict[str, Any]:
    rows = []
    for case in cases():
        question = TypeAdapter(QuestionDefinition).validate_python(case["question"])
        for control in ("reference_midpoints", "generous", "harsh", "unavailable"):
            bands = case["expected"]["score_bands"]
            scores = [
                sum(bands[c.id]) / 2
                if control == "reference_midpoints"
                else 1.0
                if control == "generous"
                else 0.0
                for c in question.rubric
            ]
            raw = evaluation(
                question, case["answer"], scores, min(0.9, case["expected"]["reliability_max"])
            )
            accepted = (
                _normalize_evaluation(raw, question, case["answer"])
                if control != "unavailable"
                else None
            )
            rows.append(
                {
                    "case_id": case["id"],
                    "split": case["split"],
                    "category": case["category"],
                    "control": control,
                    "application_accepted": accepted is not None,
                    "criteria": [
                        {
                            "id": c.id,
                            "score": s,
                            "expected_band": bands[c.id],
                            "within_authored_band": bands[c.id][0] <= s <= bands[c.id][1],
                            "false_positive_credit": s >= 0.7 and bands[c.id][1] < 0.7,
                            "false_negative_credit": s <= 0.2 and bands[c.id][0] >= 0.65,
                        }
                        for c, s in zip(question.rubric, scores, strict=True)
                    ]
                    if accepted
                    else [],
                    "quote_grounded": _valid_evaluation(accepted, question, case["answer"])
                    if accepted
                    else None,
                }
            )
    summaries = []
    for name in ("reference_midpoints", "generous", "harsh", "unavailable"):
        selected = [r for r in rows if r["control"] == name]
        items = [c for row in selected for c in row["criteria"]]
        summaries.append(
            {
                "control": name,
                "cases": len(selected),
                "accepted": sum(r["application_accepted"] for r in selected),
                "criterion_count": len(items),
                "within_authored_band": sum(c["within_authored_band"] for c in items),
                "false_positive_credit": sum(c["false_positive_credit"] for c in items),
                "false_negative_credit": sum(c["false_negative_credit"] for c in items),
            }
        )
    return {
        "provenance": "Deliberately assigned scores, not generated judgments. Midpoint "
        "control is self-consistency only; these are NOT model accuracy "
        "estimates.",
        "summary": summaries,
        "cases": rows,
        "real_provider": {
            "requests": 0,
            "criterion_agreement": None,
            "false_accepted_evidence": None,
            "false_rejected_evidence": None,
            "tokens": None,
            "latency_ms": None,
            "cost": None,
        },
    }


def profile_controls() -> list[dict[str, Any]]:
    fixtures = [
        (
            "own_exact",
            {"s1": "Atlas: I implemented request validation."},
            ProfileProject(
                name="Atlas", contribution="I implemented request validation", span_ids=["s1"]
            ),
            True,
        ),
        (
            "team_fragment",
            {"s1": "Atlas: My teammate implemented Redis caching; I wrote tests."},
            ProfileProject(name="Atlas", contribution="implemented Redis caching", span_ids=["s1"]),
            False,
        ),
        (
            "cross_project",
            {"s1": "Atlas: I wrote tests.", "s2": "Beacon: I deployed Redis caching."},
            ProfileProject(
                name="Atlas", contribution="I deployed Redis caching", span_ids=["s1", "s2"]
            ),
            False,
        ),
        (
            "negation_flip",
            {"s1": "Atlas: I did not deploy Redis."},
            ProfileProject(
                name="Atlas", contribution="deploy Redis", technologies=["Redis"], span_ids=["s1"]
            ),
            False,
        ),
        (
            "unsupported_metric",
            {"s1": "Atlas: I wrote tests."},
            ProfileProject(name="Atlas", metrics=["99 percent faster"], span_ids=["s1"]),
            False,
        ),
        (
            "missing_valid_claim",
            {"s1": "Atlas: I wrote tests and measured query latency."},
            None,
            True,
        ),
    ]
    rows = []
    for name, sources, proposal, expected in fixtures:
        output = CandidateProfileOutput(projects=[proposal] if proposal else [])
        accepted = grounded_profile(output, sources)
        rows.append(
            {
                "id": name,
                "expected_semantic_keep": expected,
                "application_kept": bool(accepted.projects),
                "sources": sources,
                "proposal": output.model_dump(),
                "deterministic_claim_count": len(sources),
                "note": "Deterministic source retention preserves claims, not project "
                "extraction or demonstrated mastery.",
            }
        )
    return rows


def planner_controls() -> list[dict[str, Any]]:
    rows = []
    for role in get_active_roles():
        ids = [c.id for c in role.competencies]
        for name, order in [
            ("complete_reversed", ids[::-1]),
            ("missing", ids[:-1]),
            ("duplicate", ids[:-1] + [ids[0]]),
            ("invented", ids + ["invented.competency"]),
        ]:
            accepted = _validate_blueprint(InterviewBlueprintOutput(competency_ids=order), set(ids))
            fallback = _fallback_blueprint(ids)
            rows.append(
                {
                    "role": role.id,
                    "control": name,
                    "required": len(ids),
                    "proposal_full_coverage": accepted is not None,
                    "effective_full_coverage": set((accepted or fallback).competency_ids)
                    == set(ids),
                    "deterministic_full_coverage": set(fallback.competency_ids) == set(ids),
                    "priority_usefulness": None,
                    "additional_model_call_value": None,
                }
            )
    return rows


def report_controls() -> list[dict[str, Any]]:
    facts: dict[str, object] = {
        "display_title": "Synthetic early-career assessment",
        "competencies": [
            {
                "competency_id": "ml.preprocessing",
                "name": "Preprocessing",
                "status": "insufficient_evidence",
                "assessment_basis": "Only one independent example was observed.",
                "next_practice": "Collect an independent example without test leakage.",
                "evidence_summary": ["I split before fitting."],
            }
        ],
    }
    section = ReportSection(
        competency_id="ml.preprocessing",
        classification="insufficient_evidence",
        explanation="Only one independent example was observed.",
        evidence_indices=[0],
    )
    proposals = {
        "faithful": ReportOutput(sections=[section]),
        "invented_strength": ReportOutput(
            sections=[section.model_copy(update={"classification": "strong_evidence"})]
        ),
        "unsupported_readiness": ReportOutput(
            narrative="The candidate is ready to be hired.", sections=[section]
        ),
        "unsupported_explanation": ReportOutput(
            sections=[
                section.model_copy(
                    update={"explanation": "The candidate proved all production skills."}
                )
            ]
        ),
        "missing_coverage": ReportOutput(sections=[]),
        "invented_reference": ReportOutput(
            sections=[section.model_copy(update={"evidence_indices": [5]})]
        ),
    }
    return [
        {
            "control": name,
            "application_accepted": _validated_report_narrative(output, facts) is not None,
            "fallback": _fallback_narrative(facts),
            "usefulness_vs_fallback": None,
        }
        for name, output in proposals.items()
    ]


def interviewer_controls() -> dict[str, Any]:
    # Reuse the historically inspected holdout as a regression, never an unseen quality set.
    from app.evals.question_repair import benchmark

    result = benchmark("holdout")
    return {
        "provenance": "Previously inspected Stage4.1 authored wording regression, not "
        "independent semantic quality",
        "result": result,
        "human_usefulness": None,
    }


class PromptCapture:
    """Record existing prompt interfaces without creating a model or network transport."""

    def __init__(self) -> None:
        self.calls: list[dict[str, Any]] = []

    def invoke(
        self,
        role: AgentRole,
        system_prompt: str,
        user_prompt: str,
        output_type: type[BaseModel],
        strict_schema: bool,
    ) -> InvocationResult:
        self.calls.append(
            {
                "role": role.value,
                "system": system_prompt,
                "user": user_prompt,
                "schema": output_type.model_json_schema(),
                "strict": strict_schema,
            }
        )
        return InvocationResult(None, "offline-prompt-capture", "not_executed", "offline_only", 0)


def paired_prompt_proposal() -> dict[str, Any]:
    capture = PromptCapture()
    selected = [r for r in cases() if r["id"] in {"s8a-1-correct", "s8a-3-partial"}]
    rows = []
    suffix = (
        " For each criterion, distinguish an implemented mechanism from a "
        "proposed test and from an observed result. "
        "Do not award verification credit for implementation-only prose or an "
        "explicitly unhandled failure. "
        "Term mentions alone are not reasoning. Use conservative reliability "
        "for ambiguous or unassessable answers. "
        "When a quote occurs more than once, identify its intended exact "
        "occurrence. Never infer a missing accomplishment."
    )
    for case in selected:
        rubric = json.dumps(
            [{"id": c["id"], "description": c["description"]} for c in case["question"]["rubric"]]
        )
        services.evaluate_answer(capture, case["question"]["template"], case["answer"], rubric)
        baseline = capture.calls[-1]
        improved = {**baseline, "system": baseline["system"] + suffix}
        rows.append(
            {
                "case_id": case["id"],
                "baseline": baseline,
                "improved": improved,
                "rubric_sha256": hashlib.sha256(rubric.encode()).hexdigest(),
                "answer_sha256": hashlib.sha256(case["answer"].encode()).hexdigest(),
            }
        )
    return {
        "status": "historical_proposal_retired_not_executable",
        "model": "historical-free-model",
        "requests": 4,
        "metadata_gets": [],
        "maximum_total_http_requests": 6,
        "maximum_message_utf8_bytes_per_request": 8000,
        "maximum_serialized_body_bytes_per_request": 24000,
        "max_completion_tokens_per_request": 1800,
        "max_completion_tokens_total": 7200,
        "wall_seconds": 90,
        "adapter_deadline_per_evaluator_seconds": 15,
        "retry_policy": "Existing bounded_smoke disables transport retries; one attempt per "
        "call, shared SmokeBudget(4,90). Stop on first failure.",
        "availability": "Historical proposal only; live execution retired "
        "during DeepSeek migration.",
        "spending": "Only proceed if approved catalog preflight still advertises zero "
        "input/output prices and exact free ID; otherwise stop. No paid "
        "fallback. Billing remains unmeasured.",
        "input_token_limit": "Input tokens unknown; prompt bytes and "
        "characters are reviewable, not token counts.",
        "stop_conditions": [
            "429 or any transport/schema/application failure",
            "model missing or nonzero advertised prices",
            "returned model identity mismatch",
            "4 attempts or90 seconds",
            "budget cannot be enforced",
        ],
        "pairs": rows,
    }


POSITIVE_ANSWERS = {
    "ml.preprocessing.leakage": [
        "The scaler is fitted only on the training partition. I assert the "
        "exact row IDs received by fit, then transform validation rows without "
        "refitting. This prevents validation statistics influencing the "
        "learned transform.",
        "Feature selection also learns from labels, so I place it inside each "
        "cross-validation training fold. I use a pipeline and a test that "
        "makes held-out features extreme to detect accidental full-dataset "
        "fitting.",
        "For grouped patient examples I separate patient identities across the "
        "split before training any preprocessing. I check group disjointness "
        "and fit calls to avoid a patient's future measurements appearing in "
        "training.",
        "For forecasting I make splits in time order and construct features "
        "using only observations available at the forecast origin. A "
        "walk-forward test asserts that no later timestamp enters transform "
        "fitting.",
    ],
    "backend.api-design.idempotency": [
        "I persist owner-scoped request keys under a unique constraint and "
        "bind each key to a payload fingerprint. I race identical requests and "
        "verify one processing owner; a reused key with a different payload is "
        "rejected.",
        "A payment call uses the same provider idempotency key on every retry, "
        "even after process restart. I simulate losing the provider response "
        "and reconcile the result instead of issuing a new payment identity.",
        "I atomically claim a key and persist its final response so another "
        "worker can replay it. A two-worker barrier test checks one charge and "
        "identical responses; pending operations have bounded recovery rather "
        "than indefinite locks.",
        "I distinguish failure before payment from an unknown result after "
        "timeout. I query or reconcile the existing provider operation using "
        "its stable key and test crashes at each boundary to prevent duplicate "
        "external effects.",
    ],
    "devops.containers.limits": [
        "I compare peak memory with the configured hard limit and correlate "
        "OOMKilled with the restart time. I reproduce a bounded workload and "
        "confirm the OOM event disappears after fixing the allocation issue "
        "rather than assuming every restart is memory related.",
        "CPU throttling can raise latency without killing a container for "
        "memory. I inspect throttled time and request latency separately from "
        "cgroup memory events, changing one resource setting at a time under "
        "the same test load.",
        "Exit code 137 indicates a kill signal but does not establish its "
        "cause. I inspect runtime OOM status and host events before concluding "
        "memory exhaustion, then repeat the workload to validate the diagnosis.",
        "A memory ceiling bounds one container but does not prove the host has "
        "enough spare memory. I record both container and host pressure during "
        "a controlled test and reserve headroom, comparing peaks and errors "
        "after the change.",
    ],
}


def propagation(db: Session, role_id: str, mode: str) -> dict[str, Any]:
    """Exercise the actual evidence/report/learning path with explicitly injected judgments."""
    case = next(r for r in cases() if r["role_id"] == role_id and r["topic_id"] in POSITIVE_ANSWERS)
    role = get_role(role_id)
    assert role
    reference = TypeAdapter(QuestionDefinition).validate_python(case["question"])
    competency = next(c for c in role.competencies if c.id == reference.primary_competency_id)
    topic = next(t for t in competency.subtopics if t.id == case["topic_id"])
    user = User(email=f"{role_id}-{mode}@synthetic.invalid", password_hash="not-a-login-account")
    db.add(user)
    db.flush()
    session = AssessmentSession(
        user_id=user.id,
        role_id=role.id,
        role_version=role.version,
        status="active",
        mode="adaptive_role",
        question_budget=12,
    )
    db.add(session)
    db.flush()
    for c in role.competencies:
        db.add(
            SessionCompetencyState(
                session_id=session.id,
                competency_id=c.id,
                competency_version=c.version,
                role_importance=c.importance,
            )
        )
    db.flush()
    traces = []
    bad = [
        r["answer"]
        for r in cases()
        if r["topic_id"] == topic.id
        and r["category"] in {"incorrect", "ambiguous", "contradictory", "unassessable"}
    ]
    for index, method in enumerate(("mechanism", "decision", "diagnosis", "validation")):
        objective = Objective(
            competency.id, topic, method, "normal_operation", 0.55, "deepen", None
        )
        question = replace(
            _objective_question(reference, objective, None), id=f"stage8a.{mode}.{index}"
        )
        answer = (
            bad[index]
            if mode == "generous"
            else POSITIVE_ANSWERS[topic.id][0]
            if mode == "repeated"
            else POSITIVE_ANSWERS[topic.id][index]
        )
        scores = (
            [0.95] * 3
            if mode in {"correct", "repeated"}
            else [1.0] * 3
            if mode == "generous"
            else [0.05] * 3
            if mode == "harsh"
            else [0.8, 0.3, 0.2]
        )
        if mode == "contradictory":
            scores = [0.95 if index % 2 == 0 else 0.05] * 3
        turn = InterviewTurn(
            session_id=session.id,
            sequence=index + 1,
            question_id=question.id,
            question_version=question.version,
            primary_competency_id=competency.id,
            question_intent="deepen",
            difficulty=question.difficulty,
            assessment_objective={"subtopic_id": topic.id},
            encrypted_question=encrypt_text(question.template),
            encrypted_answer=encrypt_text(answer),
            rubric_snapshot=asdict(question),
            status="evaluated_without_evidence" if mode == "unavailable" else "evaluated",
        )
        db.add(turn)
        db.flush()
        raw = evaluation(question, answer, scores)
        accepted = _normalize_evaluation(raw, question, answer) if mode != "unavailable" else None
        if accepted:
            _apply_evaluation(db, session, turn, question, accepted, answer)
            reconcile_evidence(db, turn, accepted, answer)
        db.flush()
        state = db.scalar(
            select(SessionCompetencyState).where(
                SessionCompetencyState.session_id == session.id,
                SessionCompetencyState.competency_id == competency.id,
            )
        )
        assert state
        traces.append(
            {
                "turn": index + 1,
                "question": question.template,
                "answer": answer,
                "scores": scores if accepted else None,
                "application_accepted": accepted is not None,
                "mastery": state.mastery,
                "uncertainty": state.uncertainty,
                "independent_evidence": state.independent_evidence_count,
                "contradictions": state.contradiction_count,
            }
        )
    session.status = "completed"
    session.completed_at = now()
    db.flush()
    report = ensure_report(db, user, session)
    db.flush()
    facts = report.facts
    classification = next(
        item
        for item in cast(list[dict[str, Any]], facts["competencies"])
        if item["competency_id"] == competency.id
    )
    knowledge = project(db, session.id, role, facts)
    content = plan(role.id, knowledge, 180)
    target = next(k for k in knowledge if k.topic_id == topic.id)
    before = (report.encrypted_facts, report.encrypted_narrative)
    assert ensure_report(db, user, session).id == report.id
    preserved = before == (report.encrypted_facts, report.encrypted_narrative)
    evidence = list(
        db.scalars(select(CompetencyEvidence).where(CompetencyEvidence.session_id == session.id))
    )
    return {
        "role": role.id,
        "mode": mode,
        "provenance": "Assigned criterion scores and authored synthetic answers; actual "
        "deterministic pipeline, not model judgments or adaptive policy "
        "simulation.",
        "traces": traces,
        "criterion_rows": sum(e.criterion_id != "aggregate" for e in evidence),
        "aggregate_rows": sum(e.criterion_id == "aggregate" for e in evidence),
        "report_classification": classification["status"],
        "report_basis": classification["assessment_basis"],
        "knowledge_state": target.state,
        "actions": [{"topic": a.topic_id, "kind": a.kind} for a in content.actions],
        "target_actions": [a.kind for a in content.actions if a.topic_id == topic.id],
        "unmet": [u.model_dump() for u in content.unmet if u.topic_id == topic.id],
        "report_ciphertext_unchanged_on_reload": preserved,
    }


def run_offline(db: Session) -> dict[str, Any]:
    from app.config import Settings, get_settings
    from app.evals.agent_usefulness import fixture, invoke

    prompts = PromptCapture()
    for agent in ("profile", "planner", "interviewer", "evaluator", "report"):
        invoke(prompts, agent, fixture(agent))
    settings = get_settings()
    configuration = {
        name: {"default": Settings.model_fields[name].default, "resolved": getattr(settings, name)}
        for name in (
            "model_profile",
            "model_planner",
            "model_interviewer",
            "model_evaluator",
            "model_report",
        )
    }
    scenarios = [
        propagation(db, role.id, mode)
        for role in get_active_roles()
        for mode in (
            "correct",
            "generous",
            "harsh",
            "partially_supported",
            "unavailable",
            "contradictory",
            "repeated",
        )
    ]
    db.commit()
    paired = paired_prompt_proposal()
    for pair in paired["pairs"]:
        for arm in ("baseline", "improved"):
            request = pair[arm]
            request["message_characters"] = len(request["system"]) + len(request["user"])
            request["message_utf8_bytes"] = len((request["system"] + request["user"]).encode())
    return {
        "provenance": "Offline authored controls and fault injection only; zero hosted "
        "requests and zero independently reviewed labels.",
        "evaluator": evaluator_controls(),
        "profile": profile_controls(),
        "planner": planner_controls(),
        "interviewer": interviewer_controls(),
        "report": report_controls(),
        "propagation": scenarios,
        "conflict_resolution": contradiction_resolution_controls(db),
        "hosted_proposal": paired,
        "existing_prompt_snapshots": prompts.calls,
        "provider_configuration": {
            "models": configuration,
            "generation_credentials": "explicitly disabled",
            "availability": "not checked; no metadata HTTP request authorized",
            "per_http_timeout_seconds": settings.model_timeout_seconds,
        },
    }


def contradiction_resolution_controls(db: Session) -> list[dict[str, Any]]:
    rows = []
    case = next(r for r in cases() if r["id"] == "s8a-1-correct")
    question = TypeAdapter(QuestionDefinition).validate_python(case["question"])
    wrong = next(r["answer"] for r in cases() if r["id"] == "s8a-1-incorrect")
    for control in ("strong_answer_only", "unsupported_resolution_flag", "explicit_correction"):
        user = User(email=f"resolution-{control}@synthetic.invalid", password_hash="synthetic")
        db.add(user)
        db.flush()
        session = AssessmentSession(user_id=user.id, role_id=case["role_id"], status="active")
        db.add(session)
        db.flush()
        db.add(
            SessionCompetencyState(
                session_id=session.id,
                competency_id=question.primary_competency_id,
                competency_version="v2.0",
                role_importance=1.0,
            )
        )
        db.flush()
        previous = []
        for index, answer in enumerate((case["answer"], wrong)):
            q = replace(question, novelty_family=f"conflict-{index}")
            turn = InterviewTurn(
                session_id=session.id,
                sequence=index + 1,
                question_id=q.id,
                question_version=q.version,
                rubric_snapshot=asdict(q),
                primary_competency_id=q.primary_competency_id,
                encrypted_question=encrypt_text(q.template),
                encrypted_answer=encrypt_text(answer),
                status="evaluated",
            )
            db.add(turn)
            db.flush()
            _apply_evaluation(
                db,
                session,
                turn,
                q,
                evaluation(q, answer, [0.95 if index == 0 else 0.05] * 3),
                answer,
            )
            db.flush()
            record = db.scalar(
                select(CompetencyEvidence).where(
                    CompetencyEvidence.turn_id == turn.id,
                    CompetencyEvidence.criterion_id == "concept",
                )
            )
            assert record is not None
            previous.append(record)
        conflict = EvidenceContradiction(
            session_id=session.id,
            competency_id=question.primary_competency_id,
            evidence_a_id=previous[0].id,
            evidence_b_id=previous[1].id,
            encrypted_conflict_summary=encrypt_text("Training-only versus full-data fitting"),
            status="OPEN",
        )
        db.add(conflict)
        db.flush()
        answer = (
            (
                "My earlier training-only statement was contradicted by fitting all rows. "
                "The full-data fit was a mistake; the corrected pipeline fits only "
                "the training fold, "
                "which I verify using logged fit row identities."
            )
            if control == "explicit_correction"
            else (
                "I can explain HTTP caching and would test cache invalidation "
                "under concurrent requests. "
                "This says nothing about my earlier or later preprocessing claims."
            )
        )
        turn = InterviewTurn(
            session_id=session.id,
            sequence=3,
            question_id=question.id,
            question_version=question.version,
            rubric_snapshot=asdict(question),
            primary_competency_id=question.primary_competency_id,
            question_intent="resolve_contradiction",
            encrypted_question=encrypt_text(
                "Reconcile the earlier and later preprocessing claims?"
            ),
            encrypted_answer=encrypt_text(answer),
            status="evaluated",
        )
        db.add(turn)
        db.flush()
        output = evaluation(question, answer, [0.95] * 3)
        if control != "strong_answer_only":
            output.conflict_resolutions = [
                ConflictResolution(
                    conflict_id=conflict.id,
                    reconciled=True,
                    start_offset=0,
                    end_offset=len(answer),
                    quote=answer,
                )
            ]
        _apply_evaluation(db, session, turn, question, output, answer)
        reconcile_evidence(db, turn, output, answer)
        rows.append(
            {
                "control": control,
                "expected_semantic_resolution": control == "explicit_correction",
                "application_resolved": conflict.status == "RESOLVED",
                "quoted_answer": answer,
                "provenance": "Injected reconciliation outputs, not model error rates.",
            }
        )
    db.flush()
    return rows
