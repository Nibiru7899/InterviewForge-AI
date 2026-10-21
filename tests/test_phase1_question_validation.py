"""Source-reviewed authored regressions, not independent human quality labels."""

import pytest
from app.application.interviews import _objective_question, _question_validation
from app.assessment.objectives import Objective, validate_objective
from app.assessment.questions import get_questions
from app.roles.topics import topics_for

# Each negative isolates topic drift or scenario drift; positives request observable
# ML reasoning without requiring the display label. Expected decisions were reviewed
# against the topic evidence definition, not the validator's vocabulary.
CASES = [
    (
        "baselines",
        "edge_case",
        True,
        (
            "With 99% negative training labels, how does always predicting the majority class "
            "hide missed positives?"
        ),
    ),
    (
        "baselines",
        "edge_case",
        True,
        "When class counts are tied, how should a majority-class predictor choose its output?",
    ),
    (
        "baselines",
        "edge_case",
        True,
        (
            "If every training label is negative, why can a constant classifier look accurate "
            "while detecting no positives?"
        ),
    ),
    (
        "baselines",
        "normal_operation",
        True,
        (
            "How does the training class distribution determine a majority-class predictor's "
            "output on held-out examples?"
        ),
    ),
    (
        "baselines",
        "normal_operation",
        True,
        (
            "How would comparing a neural classifier with a constant predictor establish "
            "whether training adds value?"
        ),
    ),
    (
        "baselines",
        "normal_operation",
        True,
        (
            "How would you compare a forecasting model against a seasonal naive forecast on "
            "held-out data?"
        ),
    ),
    (
        "baselines",
        "changed_constraints",
        True,
        (
            "If class proportions change after deployment, how would you compare a "
            "majority-class predictor with a learned classifier?"
        ),
    ),
    (
        "baselines",
        "edge_case",
        False,
        "How does a baseline recipe improve cooking time in a restaurant?",
    ),
    (
        "baselines",
        "normal_operation",
        False,
        "How would you compare a simple baseline recipe with a complex restaurant menu?",
    ),
    (
        "baselines",
        "normal_operation",
        False,
        "How does baseline font size improve a classifier dashboard's readability?",
    ),
    (
        "baselines",
        "normal_operation",
        False,
        (
            "How does gradient descent update a neural classifier's weights using the baseline "
            "learning rate?"
        ),
    ),
    (
        "baselines",
        "edge_case",
        False,
        (
            "How does the training class distribution determine a majority-class predictor's "
            "output on held-out examples?"
        ),
    ),
    (
        "baselines",
        "edge_case",
        False,
        "In an edge case, how would you compare a complex classifier against a simple predictor?",
    ),
    (
        "baselines",
        "changed_constraints",
        False,
        (
            "How would a simple predictor help establish whether a complex classifier adds "
            "useful value?"
        ),
    ),
    (
        "metrics",
        "normal_operation",
        True,
        "How do false negatives and false positives affect precision and recall differently?",
    ),
    (
        "metrics",
        "normal_operation",
        True,
        (
            "Why can two classifiers have equal accuracy but different costs from missed "
            "positive cases?"
        ),
    ),
    (
        "metrics",
        "edge_case",
        True,
        (
            "If a classifier predicts no positives, how should precision be reported when its "
            "denominator is zero?"
        ),
    ),
    (
        "metrics",
        "edge_case",
        True,
        (
            "When only one percent of labels are positive, why can accuracy hide a classifier's"
            " missed cases?"
        ),
    ),
    (
        "metrics",
        "changed_constraints",
        True,
        (
            "If the cost of false negatives doubles, why would you choose recall over accuracy "
            "for classifier evaluation?"
        ),
    ),
    (
        "metrics",
        "normal_operation",
        False,
        "How do evaluation metrics improve restaurant cooking time?",
    ),
    (
        "metrics",
        "normal_operation",
        False,
        "How does the precision of a kitchen scale affect a recipe's accuracy?",
    ),
    (
        "metrics",
        "normal_operation",
        False,
        "How would you change the font used to display classifier accuracy and recall metrics?",
    ),
    (
        "metrics",
        "normal_operation",
        False,
        "How do you collect CPU utilization metrics for a classifier server?",
    ),
    (
        "metrics",
        "edge_case",
        False,
        "How do false negatives and false positives affect precision and recall differently?",
    ),
    (
        "metrics",
        "edge_case",
        False,
        "In an edge case, how do precision and recall measure classifier errors?",
    ),
    (
        "metrics",
        "changed_constraints",
        False,
        (
            "Why can two classifiers have equal accuracy but different costs from missed "
            "positive cases?"
        ),
    ),
    (
        "metrics",
        "normal_operation",
        True,
        "How do false alarms affect the positive predictive value of a classifier?",
    ),
    (
        "baselines",
        "normal_operation",
        False,
        "How would you compare a simple predictor and a complex classifier "
        "as names for restaurant dishes?",
    ),
    (
        "baselines",
        "normal_operation",
        False,
        "How does a majority-class predictor's training label distribution "
        "determine restaurant seating?",
    ),
]


def objective(topic, scenario="normal_operation", method="mechanism", project=None):
    competency = "ml.fundamentals" if topic == "baselines" else "ml.evaluation"
    selected = next(t for t in topics_for(competency) if t.id.endswith(f".{topic}"))
    return Objective(competency, selected, method, scenario, 0.35, "deepen", project)


@pytest.mark.parametrize("topic,scenario,expected,question", CASES)
def test_reviewed_ml_decisions(topic, scenario, expected, question):
    failures = validate_objective(question, objective(topic, scenario), None)
    assert (not failures) == expected, failures
    # All these examples are structurally valid; content and scenario checks must
    # reject the negatives independently of structural quality.
    assert _question_validation(question, [], None) == (True, [])


@pytest.mark.parametrize("topic", ["baselines", "metrics"])
@pytest.mark.parametrize("scenario", ["normal_operation", "edge_case", "changed_constraints"])
@pytest.mark.parametrize("method", ["mechanism", "decision", "diagnosis", "validation"])
@pytest.mark.parametrize("project", [None, "Atlas"])
def test_fallbacks_pass_independent_guards(topic, scenario, method, project):
    obj = objective(topic, scenario, method, project)
    ref = next(
        q for q in get_questions("ai-ml-engineer") if q.primary_competency_id == obj.competency_id
    )
    question = _objective_question(ref, obj, project).template
    assert not validate_objective(question, obj, project)
    context = {"name": project, "technologies": []} if project else None
    assert _question_validation(question, [], context) == (True, [])
    assert "repeats_previous_question" in _question_validation(question, [question], context)[1]


def test_quality_grounding_and_novelty_are_separate_from_objective():
    question = "For Atlas, how do false negatives affect a classifier's recall?"
    obj = objective("metrics", project="p1")
    assert not validate_objective(question, obj, "Atlas")
    assert (
        "reveals_assessment_internals"
        in _question_validation(question.replace("recall", "recall rubric"), [], None)[1]
    )
    fabricated = question.replace("For Atlas", "In Atlas using Kafka")
    assert not validate_objective(fabricated, obj, "Atlas")
    assert (
        "unsupported_project_claim"
        in _question_validation(fabricated, [], {"name": "Atlas", "technologies": ["Python"]})[1]
    )
    assert "missing_selected_project" in validate_objective(question, obj, "Orion")


@pytest.mark.parametrize("topic", ["baselines", "metrics"])
def test_scenario_drift_has_its_own_failure(topic):
    question = next(q for t, s, good, q in CASES if t == topic and s == "normal_operation" and good)
    assert validate_objective(question, objective(topic, "edge_case"), None) == [
        "does_not_test_selected_scenario"
    ]


def test_evidence_method_and_question_shape_are_independent():
    question = "Explain how false negatives affect a classifier's recall?"
    assert validate_objective(question, objective("metrics", method="decision"), None) == [
        "does_not_test_evidence_objective"
    ]
    assert not validate_objective(question, objective("metrics"), None)
    assert (
        "not_one_bounded_question"
        in _question_validation(question + " What is precision?", [], None)[1]
    )


def test_restaurant_context_does_not_make_an_ml_comparison_irrelevant():
    question = (
        "How would you compare a restaurant demand forecasting model "
        "against a seasonal naive forecast on held-out data?"
    )
    assert not validate_objective(question, objective("baselines"), None)
