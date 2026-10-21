from app.evals.capability_benchmark import run_capability_evaluation


def test_controlled_capability_evaluation_passes_all_defined_scenarios() -> None:
    results = run_capability_evaluation()
    assert all(result["passed"] == result["total"] for result in results)
