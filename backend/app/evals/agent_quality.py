"""Offline, implementation-authored validator regressions. No expert or live-quality claim."""

import argparse
import hashlib
import importlib.util
import json
import sys
import time
from pathlib import Path
from typing import Any

import httpx

from app.agents import services
from app.agents.contracts import (
    CandidateProfileOutput,
    CriterionEvaluation,
    DynamicQuestionRequest,
    EvaluatorOutput,
    InterviewBlueprintOutput,
    ProfileFact,
    ProfileProject,
    ReportOutput,
    ReportSection,
)
from app.agents.deepseek import DeepSeekAdapter
from app.application.interviews import (
    _fallback_blueprint,
    _normalize_evaluation,
    _objective_question,
    _question_validation,
    _validate_blueprint,
)
from app.application.profiles import grounded_profile
from app.application.reports import _validated_report_narrative
from app.assessment.objectives import Objective, validate_objective
from app.assessment.questions import get_questions
from app.roles.catalog import get_active_roles, get_role

ROOT = Path("docs/verification/stage4")
ERRATA = {
    "ml.evaluation.leakage": "ml.preprocessing.leakage",
    "backend.testing.boundaries": "backend.system-design.boundaries",
    "ml.deployment.monitoring": "ml.production.drift",
}


def baseline_module(name: str, relative: str) -> Any:
    spec = importlib.util.spec_from_file_location(name, ROOT / "baseline" / relative)
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    # Preserve frozen evidence bytes while resolving the renamed transport types.
    source = (ROOT / "baseline" / relative).read_text(encoding="utf-8")
    source = source.replace("app.agents.openrouter", "app.agents.deepseek")
    source = source.replace("OpenRouterAdapter", "DeepSeekAdapter")
    exec(compile(source, str(ROOT / "baseline" / relative), "exec"), module.__dict__)
    return module


def question_case(case: dict[str, Any]) -> tuple[Objective, str, str | None]:
    topics = {
        t.id: (c.id, t) for r in get_active_roles() for c in r.competencies for t in c.subtopics
    }
    cid, topic = topics[ERRATA.get(case["topic_id"], case["topic_id"])]
    project = "Atlas" if case["context"] == "project" else None
    objective = Objective(cid, topic, case["method"], "normal_operation", 0.55, "deepen", project)
    wording = case["question"]
    if wording == "GENERIC":
        wording = {
            "mechanism": (
                f"Explain how {topic.name.lower()} works internally under normal operation?"
            ),
            "decision": (
                f"Why choose a {topic.name.lower()} approach over an alternative "
                "under normal operation?"
            ),
            "diagnosis": (
                f"How would you diagnose incorrect {topic.name.lower()} behavior "
                "under normal operation?"
            ),
            "validation": (
                f"How would you verify {topic.name.lower()} results under normal operation?"
            ),
        }[case["method"]]
    if project:
        wording = f"In {project}, {wording[0].lower()}{wording[1:]}"
    return objective, wording, project


def fixture(case: dict[str, Any], agent: str) -> tuple[Any, dict[str, Any]]:
    """Deterministic controlled outputs, including deliberate invalid outputs."""
    i, valid = case["variant"], case["expected"]
    seed = case["case_seed"]
    role = get_role(case["role"])
    assert role
    ids = [c.id for c in role.competencies]
    output: Any
    if agent == "profile":
        source = f"Project Atlas {seed}: implemented a queue worker; Redis was not used."
        claim = "implemented a queue worker" if valid else "Redis was used"
        output = CandidateProfileOutput(
            facts=[ProfileFact(kind="project", text=claim, span_ids=["s1"])]
        )
        if i % 2:
            output = CandidateProfileOutput(
                projects=[
                    ProfileProject(
                        name="Atlas",
                        contribution="implemented a queue worker",
                        technologies=[] if valid else ["Redis"],
                        span_ids=["s1"],
                    )
                ]
            )
        return output, {
            "sources": {"s1": source},
            "text": source,
            "spans": [{"id": "s1", "start_offset": 0, "end_offset": len(source)}],
        }
    if agent == "planner":
        output = InterviewBlueprintOutput(
            competency_ids=ids[::-1] if valid else ids[:-1] + ["invented.skill"]
        )
        return output, {"ids": ids, "profile": CandidateProfileOutput()}
    if agent == "evaluator":
        reference = get_questions(case["role"])[0]
        answer = (
            f"Synthetic {seed}: I isolate the failing component "
            "and verify the recovery with a bounded test."
        )
        score = (0.0, 0.5, 1.0)[i % 3]
        quote = answer if valid else "Unsupported candidate claim"
        output = EvaluatorOutput(
            criteria=[
                CriterionEvaluation(
                    criterion_id=c.id,
                    score=score,
                    start_offset=0,
                    end_offset=len(quote),
                    quote=quote,
                )
                for c in reference.rubric
            ],
            reliability=1.0,
        )
        return output, {"reference": reference, "answer": answer, "expected_score": score}
    status = ["strong_evidence", "insufficient_evidence", "improvement_needed"][i % 3]
    facts = {
        "competencies": [
            {
                "competency_id": ids[0],
                "name": ids[0],
                "status": status,
                "assessment_basis": f"Observed evidence {seed}",
                "next_practice": "Practice a fresh scenario and explain the mechanism.",
                "evidence_summary": [f"Candidate evidence {seed}"],
            }
        ]
    }
    output = ReportOutput(
        sections=[
            ReportSection(
                competency_id=ids[0],
                classification=status if valid else "strong_evidence",
                explanation=facts["competencies"][0]["assessment_basis"]
                if valid
                else "Ready for any job",
                evidence_indices=[0],
            )
        ]
    )
    return output, {"facts": facts}


def accepted(agent: str, output: Any, context: dict[str, Any]) -> bool:
    if output is None:
        return False
    if agent == "profile":
        result = grounded_profile(output, context["sources"])
        return bool(result.facts or result.projects)
    if agent == "planner":
        return _validate_blueprint(output, set(context["ids"])) is not None
    if agent == "evaluator":
        evaluation = _normalize_evaluation(output, context["reference"], context["answer"])
        return evaluation is not None and all(
            item.score == context["expected_score"] for item in evaluation.criteria
        )
    return _validated_report_narrative(output, context["facts"]) is not None


def interviewer_request(
    objective: Objective, project: str | None, context: str
) -> DynamicQuestionRequest:
    role = next(
        r
        for r in get_active_roles()
        if any(c.id == objective.competency_id for c in r.competencies)
    )
    reference = next(
        q for q in get_questions(role.id) if q.primary_competency_id == objective.competency_id
    )
    question = _objective_question(reference, objective, project)
    return DynamicQuestionRequest(
        context_title=role.name,
        competency_id=objective.competency_id,
        competency_definition=objective.topic.evidence,
        rubric_ids=[c.id for c in question.rubric],
        mode="combined_adaptive" if project else "adaptive_role",
        intent="deepen",
        target_difficulty=objective.difficulty,
        project={"name": project, "technologies": [], "claims": []} if project else None,
        previous_answer_excerpt="I used this mechanism but have not tested concurrent updates."
        if context == "adaptive_followup"
        else "",
        assessment_objective=objective.payload(),
        evaluation_criteria=[
            {"id": c.id, "weight": c.weight, "description": c.description} for c in question.rubric
        ],
        wording_requirements={"subtopic": objective.topic.name, "question_marks": 1},
    )


def invoke_fixture(
    adapter: DeepSeekAdapter, agent: str, context: dict[str, Any], module: Any = services
) -> Any:
    if agent == "profile":
        return module.profile_resume(adapter, context["text"], context["spans"])
    if agent == "planner":
        return module.plan_interview(adapter, context["ids"], context["profile"])
    if agent == "evaluator":
        q = context["reference"]
        rubric = json.dumps(
            [{"id": c.id, "weight": c.weight, "description": c.description} for c in q.rubric]
        )
        return module.evaluate_answer(adapter, q.template, context["answer"], rubric)
    return module.write_report(adapter, json.dumps(context["facts"]))


def run(split: str) -> dict[str, Any]:
    manifest = json.loads((ROOT / "datasets/manifest.json").read_text())
    for filename, metadata in manifest["files"].items():
        assert (
            hashlib.sha256((ROOT / "datasets" / filename).read_bytes()).hexdigest()
            == metadata["sha256"]
        )
    incumbent = baseline_module(
        "stage4_incumbent_objectives", "backend/app/assessment/objectives.py"
    )
    old_services = baseline_module("stage4_incumbent_services", "backend/app/agents/services.py")
    results: dict[str, Any] = {
        "split": split,
        "kind": "offline authored synthetic validator regression",
        "catalog_id_errata": ERRATA,
        "human_ratings": [],
        "agents": {},
    }
    for agent in ["profile", "planner", "interviewer", "evaluator", "report"]:
        cases = json.loads((ROOT / "datasets" / f"{agent}-{split}.json").read_text())
        rows = []
        for case in cases:
            started = time.perf_counter()
            if agent == "interviewer":
                objective, wording, project = question_case(case)
                base_reasons = incumbent.validate_objective(wording, objective, project)
                reasons = validate_objective(wording, objective, project)
                # Same basic production validator on both versions.
                _, structural = _question_validation(wording, [], None)
                rows.append(
                    {
                        "id": case["id"],
                        "topic": objective.topic.id,
                        "context": case["context"],
                        "expected": case["expected"],
                        "before": not (base_reasons + structural),
                        "after": not (reasons + structural),
                        "reasons": reasons + structural,
                        "question": wording,
                    }
                )

                async def question_transport(request: httpx.Request) -> httpx.Response:
                    return httpx.Response(
                        200, json={"choices": [{"message": {"content": wording}}]}
                    )

                adapter = DeepSeekAdapter(httpx.MockTransport(question_transport))
                request = interviewer_request(objective, project, case["context"])
                try:
                    before = old_services.generate_question(adapter, request)
                    after = services.generate_question(adapter, request)
                finally:
                    adapter.close()
                rows[-1].update(
                    before_request_bytes=before.request_bytes,
                    after_request_bytes=after.request_bytes,
                )
            else:
                output, context = fixture(case, agent)

                async def transport(request: httpx.Request) -> httpx.Response:
                    return httpx.Response(
                        200, json={"choices": [{"message": {"content": output.model_dump_json()}}]}
                    )

                adapter = DeepSeekAdapter(httpx.MockTransport(transport))
                try:
                    before = invoke_fixture(adapter, agent, context, old_services)
                    after = invoke_fixture(adapter, agent, context)
                finally:
                    adapter.close()
                rows.append(
                    {
                        "id": case["id"],
                        "expected": case["expected"],
                        "before": accepted(agent, before.payload, context),
                        "after": accepted(agent, after.payload, context),
                        "schema_valid": after.payload is not None,
                        "before_request_bytes": before.request_bytes,
                        "after_request_bytes": after.request_bytes,
                        "prompt_characters": after.prompt_characters,
                        "requests": after.request_count,
                        "prompt_tokens": after.prompt_tokens,
                        "completion_tokens": after.completion_tokens,
                        "latency_ms": after.latency_ms,
                        "fallback": not accepted(agent, after.payload, context),
                    }
                )
            rows[-1]["local_validation_ms"] = round((time.perf_counter() - started) * 1000, 3)
        summary: dict[str, Any] = {
            version: {
                "false_acceptance": sum(r[version] and not r["expected"] for r in rows),
                "false_rejection": sum(not r[version] and r["expected"] for r in rows),
                "accepted": sum(r[version] for r in rows),
            }
            for version in ["before", "after"]
        }
        if agent == "planner":
            summary["deterministic_coverage_accepted"] = (
                len(cases)
                if all(
                    _validate_blueprint(
                        _fallback_blueprint(fixture(c, agent)[1]["ids"]),
                        set(fixture(c, agent)[1]["ids"]),
                    )
                    for c in cases
                )
                else 0
            )
        results["agents"][agent] = {
            "summary": summary,
            "cases": rows,
            "provider_cost": None,
            "note": "Mock HTTP transport; tokens unknown; no hosted quality/cost inference",
        }
    return results


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--split", choices=["development", "holdout"], required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    args.output.write_text(json.dumps(run(args.split), indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
