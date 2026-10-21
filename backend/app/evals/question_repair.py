"""Stage 4.1 authored wording regressions; no expert quality scores or hosted inference."""

import argparse
import hashlib
import importlib.util
import json
import sys
from pathlib import Path
from typing import Any

from app.application.interviews import _objective_question, _question_validation
from app.assessment.objectives import Objective, validate_objective
from app.assessment.questions import get_questions
from app.roles.catalog import get_active_roles

ROOT = Path("docs/verification/stage4-1")


def incumbent(name: str, relative: str) -> Any:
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


def benchmark(split: str) -> dict[str, Any]:
    manifest = json.loads((ROOT / "datasets/manifest.json").read_text())
    for f, metadata in manifest["files"].items():
        assert (
            hashlib.sha256((ROOT / "datasets" / f).read_bytes()).hexdigest() == metadata["sha256"]
        )
    old = incumbent("stage41_old_objectives", "backend/app/assessment/objectives.py")
    old_quality = incumbent("stage41_old_quality", "backend/app/interviews/quality.py")
    old.empty_shell = old_quality.empty_shell
    old.EVIDENCE_ALIASES = old_quality.EVIDENCE_ALIASES
    topics = {
        t.id: (c.id, t) for r in get_active_roles() for c in r.competencies for t in c.subtopics
    }
    rows = []
    for case in json.loads((ROOT / "datasets" / f"{split}.json").read_text()):
        cid, topic = topics[case["topic_id"]]
        obj = Objective(
            cid, topic, case["method"], "normal_operation", case["difficulty"], "deepen", None
        )
        structural = _question_validation(case["question"], [], None)[1]
        reasons = validate_objective(case["question"], obj, None) + structural
        rows.append(
            {
                **case,
                "before": not (old.validate_objective(case["question"], obj, None) + structural),
                "after": not reasons,
                "reasons": reasons,
            }
        )
    return {
        "kind": "Authored frozen validator regression; no independent expert ratings",
        "split": split,
        "human_ratings": [],
        "cases": rows,
        "summary": {
            version: {
                "false_acceptance": sum(r[version] and not r["expected"] for r in rows),
                "false_rejection": sum(not r[version] and r["expected"] for r in rows),
                "negative_cases": sum(not r["expected"] for r in rows),
                "positive_cases": sum(r["expected"] for r in rows),
            }
            for version in ["before", "after"]
        },
    }


def fallbacks() -> dict[str, Any]:
    old = incumbent("stage41_old_interviews", "backend/app/application/interviews.py")
    old.scenario_prompts = incumbent(
        "stage41_old_fallbacks", "backend/app/interviews/fallbacks.py"
    ).scenario_prompts
    rows = []
    for role in get_active_roles():
        for c in role.competencies:
            ref = next(q for q in get_questions(role.id) if q.primary_competency_id == c.id)
            for t in c.subtopics:
                for method in ["mechanism", "decision", "diagnosis", "validation"]:
                    for project in [None, "Atlas"]:
                        obj = Objective(
                            c.id,
                            t,
                            method,
                            "normal_operation",
                            0.55,
                            "deepen",
                            "p1" if project else None,
                        )
                        before = old._objective_question(ref, obj, project).template
                        after = _objective_question(ref, obj, project).template
                        reasons = validate_objective(after, obj, project)
                        reasons += _question_validation(
                            after, [], {"name": project, "technologies": []} if project else None
                        )[1]
                        rows.append(
                            {
                                "role": role.id,
                                "topic_id": t.id,
                                "method": method,
                                "project": project,
                                "before": before,
                                "after": after,
                                "reasons": reasons,
                            }
                        )
    return {
        "kind": "Rendered production fallback coverage; no independent expert rating",
        "cases": rows,
        "passed": sum(not r["reasons"] for r in rows),
        "total": len(rows),
    }


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--split", choices=["development", "holdout", "fallbacks"], required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    result = fallbacks() if args.split == "fallbacks" else benchmark(args.split)
    args.output.write_text(json.dumps(result, indent=2) + "\n")
    print(
        json.dumps(
            result.get("summary", {"passed": result.get("passed"), "total": result.get("total")})
        )
    )


if __name__ == "__main__":
    main()
