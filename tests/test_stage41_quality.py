import json
from pathlib import Path

import pytest
from app.agents.catalog import validate_model
from app.assessment.objectives import Objective, validate_objective
from app.evals.question_repair import benchmark, fallbacks
from app.interviews.quality import empty_shell, has_technical_alignment
from app.roles.topics import topics_for


def test_new_development_cases_pass_without_using_original_holdouts():
    result = benchmark("development")
    assert result["summary"]["after"]["false_acceptance"] == 0
    assert result["summary"]["after"]["false_rejection"] == 0


def test_rendered_fallbacks_are_natural_probes_not_mechanism_filler():
    result = fallbacks()
    assert result["passed"] == result["total"] == 576
    for row in result["cases"]:
        assert "mechanism involved" not in row["after"]
        assert "explain the" not in row["after"].casefold()
        assert "under normal operation" not in row["after"]
        if row["project"]:
            assert "imagine this situation" in row["after"]


@pytest.mark.parametrize("label", ["model adaptation", "transactions", "operational diagnosis"])
def test_empty_shells_are_rejected_but_real_conditions_are_not(label):
    assert empty_shell(f"How would you explain the {label} mechanism involved?", label)
    assert not empty_shell(
        (
            f"How would you diagnose incorrect {label} behavior under a fixed memory limit with "
            f"two concurrent writers?"
        ),
        label,
    )


def test_technical_relationships_are_inflection_aware_and_not_bag_of_generic_words():
    assert has_technical_alignment(
        "A module rejects malformed upstream payloads", "backend.system-design.boundaries"
    )
    assert not has_technical_alignment("How does an API work?", "backend.api-design.contracts")
    assert not has_technical_alignment(
        "Which font makes the module name readable?", "backend.system-design.boundaries"
    )


def test_basic_permissions_and_project_identity_guards_remain():
    topic = next(t for t in topics_for("devops.linux") if t.id.endswith(".permissions"))
    obj = Objective("devops.linux", topic, "mechanism", "normal_operation", 0.35, "deepen", "p1")
    assert "missing_selected_project" in validate_objective(
        "How do file mode bits determine read access?", obj, "Atlas"
    )
    assert "exceeds_basic_permissions_depth" in validate_objective(
        "For Atlas, how do SELinux capabilities affect file permissions?", obj, "Atlas"
    )


def test_post_smoke_causal_probes_are_development_regressions_not_holdouts():
    from app.roles.catalog import get_active_roles

    topics = {
        t.id: (c.id, t) for r in get_active_roles() for c in r.competencies for t in c.subtopics
    }
    path = Path("docs/verification/stage4-1/live-derived-development.json")
    for case in json.loads(path.read_text())["cases"]:
        cid, topic = topics[case["topic_id"]]
        objective = Objective(cid, topic, case["method"], "normal_operation", 0.55, "deepen", None)
        assert (not validate_objective(case["question"], objective, None)) == case["expected"]


def test_catalog_preflight_fails_closed_on_missing_or_non_deepseek_models():
    catalog = {"data": [{"id": "deepseek-flash"}, {"id": "deepseek-v4-pro"}]}
    assert not validate_model("deepseek-flash", catalog, strict=False)
    assert not validate_model("deepseek-v4-pro", catalog, strict=True)
    assert validate_model("deepseek-flash", {"data": []}, strict=True) == [
        "model_absent_from_catalog"
    ]
    assert "unsupported_deepseek_model" in validate_model(
        "other-provider-model", catalog, strict=False
    )
    assert validate_model("deepseek-flash", catalog, {"data": {}}, strict=True) == [
        "unexpected_provider_endpoint_metadata"
    ]
