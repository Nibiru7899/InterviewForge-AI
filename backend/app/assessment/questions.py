from dataclasses import dataclass
from math import exp

from app.roles.catalog import RoleDefinition, get_active_roles


@dataclass(frozen=True)
class RubricCriterion:
    id: str
    weight: float
    description: str


@dataclass(frozen=True)
class QuestionDefinition:
    id: str
    version: str
    role_id: str
    primary_competency_id: str
    secondary_competencies: tuple[tuple[str, float], ...]
    question_family: str
    novelty_family: str
    template: str
    difficulty: float
    estimated_seconds: int
    information_value: float
    discrimination: float
    prerequisites: tuple[str, ...]
    rubric: tuple[RubricCriterion, ...]


_SCENARIOS = {
    "backend.python": "a Python service whose latency and memory use rose after a refactor",
    "backend.api-design": "a public order API that must evolve without breaking existing clients",
    "backend.databases": "a transaction-heavy database with slow queries and occasional deadlocks",
    "backend.frameworks": (
        "a FastAPI service whose validation, dependencies, and error boundaries need redesign"
    ),
    "backend.async": "an asynchronous worker that stalls under burst traffic",
    "backend.system-design": "a notification platform growing from one region to millions of users",
    "backend.reliability": "an API with intermittent failures and an unclear recovery strategy",
    "backend.deployment": (
        "a container release that works locally but fails during production rollout"
    ),
    "ml.python": (
        "a Python training pipeline that is slow, hard to reproduce, and difficult to test"
    ),
    "ml.fundamentals": "a classifier that performs well in training but poorly on new data",
    "ml.preprocessing": (
        "a dataset with missing values, skew, leakage risk, and changing categories"
    ),
    "ml.evaluation": "an imbalanced prediction task where accuracy hides costly failures",
    "ml.deep-learning": "a neural model that overfits while training remains unstable",
    "ml.llm-systems": "a retrieval-augmented assistant producing unsupported answers",
    "ml.production": "a deployed model whose input distribution and latency are drifting",
    "ml.responsible-evaluation": (
        "a model used across groups with unequal error rates and incomplete labels"
    ),
    "devops.linux": "a Linux host with high load, disk pressure, and an unresponsive service",
    "devops.containers": "a container that is large, runs as root, and restarts unpredictably",
    "devops.cicd": "a deployment pipeline that is slow, flaky, and permits unsafe releases",
    "devops.networking": (
        "a service reachable internally but timing out through the public endpoint"
    ),
    "devops.cloud": "a regional cloud workload requiring resilient and cost-aware architecture",
    "devops.reliability": "a customer-facing outage with unclear ownership and recovery objectives",
    "devops.observability": "a distributed service where logs, metrics, and traces disagree",
    "devops.automation": "infrastructure managed partly by hand with configuration drift",
}

_SECONDARY = {
    "backend.system-design": (("backend.reliability", 0.25),),
    "backend.deployment": (("backend.reliability", 0.20),),
    "ml.production": (("ml.evaluation", 0.25),),
    "ml.responsible-evaluation": (("ml.evaluation", 0.20),),
    "devops.cloud": (("devops.networking", 0.20),),
    "devops.observability": (("devops.reliability", 0.25),),
}


def questions_for_role(role: RoleDefinition) -> tuple[QuestionDefinition, ...]:
    questions: list[QuestionDefinition] = []
    for competency in role.competencies:
        scenario = _SCENARIOS[competency.id]
        family_prompts = (
            (
                "foundation",
                0.30,
                f"Explain the principles behind {competency.name}. Use a concrete example "
                "and identify one important trade-off.",
            ),
            (
                "applied",
                0.60,
                f"You are responsible for {scenario}. Walk through your approach, the "
                "alternatives you would reject, and how you would validate the result.",
            ),
            (
                "diagnostic",
                0.82,
                f"In {scenario}, the first attempted fix made the situation worse. Diagnose "
                "plausible causes, choose the safest next action, and describe the evidence "
                "that would confirm recovery.",
            ),
        )
        for family, difficulty, prompt in family_prompts:
            questions.append(
                QuestionDefinition(
                    id=f"{competency.id}.{family}.v1",
                    version="v2.0",
                    role_id=role.id,
                    primary_competency_id=competency.id,
                    secondary_competencies=_SECONDARY.get(competency.id, ()),
                    question_family=family,
                    novelty_family=f"{competency.id}.{family}",
                    template=prompt,
                    difficulty=difficulty,
                    estimated_seconds=180 if family != "diagnostic" else 300,
                    information_value={"foundation": 0.55, "applied": 0.78, "diagnostic": 0.92}[
                        family
                    ],
                    discrimination={"foundation": 0.45, "applied": 0.72, "diagnostic": 0.90}[
                        family
                    ],
                    prerequisites=competency.prerequisites,
                    rubric=(
                        RubricCriterion(
                            "concept", 0.35, f"Explains correct {competency.name} concepts."
                        ),
                        RubricCriterion(
                            "tradeoff", 0.35, "Explains relevant trade-offs and risks."
                        ),
                        RubricCriterion(
                            "verification", 0.30, "Provides a concrete validation approach."
                        ),
                    ),
                )
            )
    return tuple(questions)


CATALOG = {role.id: questions_for_role(role) for role in get_active_roles()}


def get_questions(role_id: str) -> tuple[QuestionDefinition, ...]:
    return CATALOG.get(role_id, ())


def difficulty_fit(mastery: float, difficulty: float) -> float:
    return exp(-abs(mastery - difficulty) / 0.25)
