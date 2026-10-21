"""Reviewed learning metadata. Catalog changes require a new version."""

import hashlib
import json
from dataclasses import asdict, dataclass

from app.roles.catalog import get_active_roles
from app.roles.shared import SHARED_CONCEPTS, SHARED_VERSION

VERSION = "learning.2026-10-20.v2"
POLICY = "weekly-bundles.v2"
VERIFIED = "2026-10-19"
VERIFICATION_TIMES = {
    "tensorflow-privacy": "2026-10-19T13:22:03.987594+00:00",
    "tensorflow-robustness": "2026-10-19T13:22:05.162612+00:00",
    "google-ml-rules": "2026-10-19T13:22:06.051877+00:00",
    "numpy-arrays": "2026-10-19T13:22:07.106463+00:00",
    "sklearn-pitfalls": "2026-10-19T13:22:07.411569+00:00",
    "sklearn-linear": "2026-10-19T13:22:07.746641+00:00",
    "sklearn-transforms": "2026-10-19T13:22:08.051350+00:00",
    "sklearn-impute": "2026-10-19T13:22:08.115036+00:00",
    "sklearn-metrics": "2026-10-19T13:22:08.201613+00:00",
    "sklearn-validation": "2026-10-19T13:22:08.774183+00:00",
    "pytorch-basics": "2026-10-19T13:22:08.871367+00:00",
    "pytorch-attention": "2026-10-19T13:22:09.275023+00:00",
    "hf-lora": "2026-10-19T13:22:09.430280+00:00",
    "hf-retrieval": "2026-10-19T13:22:10.351705+00:00",
    "hf-generation": "2026-10-19T13:22:10.906964+00:00",
    "sklearn-persistence": "2026-10-19T13:22:11.510016+00:00",
    "fairlearn-assessment": "2026-10-19T13:22:11.585542+00:00",
    "python-exceptions": "2026-10-19T13:22:12.336795+00:00",
    "docker-images": "2026-10-19T13:22:12.767456+00:00",
}


@dataclass(frozen=True)
class Edge:
    prerequisite: str
    dependent: str
    kind: str = "hard"


@dataclass(frozen=True)
class Resource:
    id: str
    title: str
    provider: str
    url: str
    topic_ids: tuple[str, ...]
    difficulty: str = "foundation"
    minutes: int = 30
    prerequisites: tuple[str, ...] = ()
    format: str = "documentation"
    access: str = "free"
    signup_required: bool = False
    verified_at: str = VERIFIED
    review_status: str = "reviewed"
    available: bool = True
    quality: int = 2


def nodes() -> dict[str, dict[str, str | float]]:
    return {
        topic.id: {
            "name": topic.name,
            "competency_id": competency.id,
            "role_id": role.id,
            "importance": competency.importance,
            "target_depth": competency.target_version,
            "evidence": topic.evidence,
        }
        for role in get_active_roles()
        for competency in role.competencies
        for topic in competency.subtopics
    }


# Entry topics make competency-level prerequisites explicit without assuming
# every topic in a prerequisite competency has been demonstrated.
ENTRY = {
    competency.id: competency.subtopics[0].id
    for role in get_active_roles()
    for competency in role.competencies
}
EDGES = tuple(
    Edge(ENTRY[prerequisite], topic.id)
    for role in get_active_roles()
    for competency in role.competencies
    for prerequisite in competency.prerequisites
    for topic in competency.subtopics
) + (
    Edge("ml.preprocessing.leakage", "ml.evaluation.validation"),
    Edge("ml.evaluation.metrics", "ml.responsible-evaluation.fairness", "soft"),
    Edge("ml.deep-learning.attention", "ml.llm-systems.adaptation", "soft"),
)


def topological(ids: set[str], edges: tuple[Edge, ...]) -> list[str]:
    if any(e.prerequisite not in ids or e.dependent not in ids for e in edges):
        raise ValueError("Invalid prerequisite reference")
    if any(e.kind not in {"hard", "soft"} for e in edges):
        raise ValueError("Invalid prerequisite kind")
    if len(set(edges)) != len(edges):
        raise ValueError("Duplicate prerequisite edge")
    remaining = set(ids)
    result: list[str] = []
    while remaining:
        ready = sorted(
            n
            for n in remaining
            if not any(e.dependent == n and e.prerequisite in remaining for e in edges)
        )
        if not ready:
            raise ValueError("Prerequisite cycle")
        result.extend(ready)
        remaining.difference_update(ready)
    return result


def _resource(slug: str, title: str, provider: str, url: str, *topics: str) -> Resource:
    return Resource(slug, title, provider, url, topics, verified_at=VERIFICATION_TIMES[slug])


RESOURCES = (
    _resource(
        "tensorflow-privacy",
        "Privacy in machine learning",
        "TensorFlow",
        "https://www.tensorflow.org/responsible_ai/privacy/guide",
        "ml.responsible-evaluation.privacy",
    ),
    _resource(
        "tensorflow-robustness",
        "Adversarial example using FGSM",
        "TensorFlow",
        "https://www.tensorflow.org/tutorials/generative/adversarial_fgsm",
        "ml.responsible-evaluation.robustness",
    ),
    _resource(
        "google-ml-rules",
        "Rules of machine learning",
        "Google",
        "https://developers.google.com/machine-learning/guides/rules-of-ml",
        "ml.production.drift",
    ),
    _resource(
        "numpy-arrays",
        "NumPy fundamentals",
        "NumPy",
        "https://numpy.org/doc/stable/user/basics.html",
        "ml.python.arrays",
    ),
    _resource(
        "sklearn-pitfalls",
        "Common pitfalls and recommended practices",
        "scikit-learn",
        "https://scikit-learn.org/stable/common_pitfalls.html",
        "ml.python.reproducibility",
        "ml.python.pipelines",
        "ml.preprocessing.leakage",
        "ml.fundamentals.generalization",
    ),
    _resource(
        "sklearn-linear",
        "Linear models",
        "scikit-learn",
        "https://scikit-learn.org/stable/modules/linear_model.html",
        "ml.fundamentals.regularization",
        "ml.fundamentals.baselines",
    ),
    _resource(
        "sklearn-transforms",
        "Preprocessing data",
        "scikit-learn",
        "https://scikit-learn.org/stable/modules/preprocessing.html",
        "ml.preprocessing.transforms",
    ),
    _resource(
        "sklearn-impute",
        "Imputation of missing values",
        "scikit-learn",
        "https://scikit-learn.org/stable/modules/impute.html",
        "ml.preprocessing.quality",
    ),
    _resource(
        "sklearn-metrics",
        "Metrics and scoring",
        "scikit-learn",
        "https://scikit-learn.org/stable/modules/model_evaluation.html",
        "ml.evaluation.metrics",
        "ml.evaluation.imbalance",
    ),
    _resource(
        "sklearn-validation",
        "Cross-validation",
        "scikit-learn",
        "https://scikit-learn.org/stable/modules/cross_validation.html",
        "ml.evaluation.validation",
    ),
    _resource(
        "pytorch-basics",
        "Learn the basics",
        "PyTorch",
        "https://docs.pytorch.org/tutorials/beginner/basics/intro.html",
        "ml.deep-learning.optimization",
        "ml.deep-learning.architecture",
    ),
    _resource(
        "pytorch-attention",
        "Transformer building blocks",
        "PyTorch",
        "https://docs.pytorch.org/tutorials/intermediate/transformer_building_blocks.html",
        "ml.deep-learning.attention",
    ),
    _resource(
        "hf-lora",
        "LoRA conceptual guide",
        "Hugging Face",
        "https://huggingface.co/docs/peft/main/en/conceptual_guides/lora",
        "ml.llm-systems.adaptation",
    ),
    _resource(
        "hf-retrieval",
        "Semantic search with FAISS",
        "Hugging Face",
        "https://huggingface.co/learn/llm-course/chapter5/6",
        "ml.llm-systems.retrieval",
    ),
    _resource(
        "hf-generation",
        "Generation strategies",
        "Hugging Face",
        "https://huggingface.co/docs/transformers/main/en/generation_strategies",
        "ml.llm-systems.generation",
    ),
    _resource(
        "sklearn-persistence",
        "Model persistence",
        "scikit-learn",
        "https://scikit-learn.org/stable/model_persistence.html",
        "ml.production.inference",
        "ml.production.releases",
    ),
    _resource(
        "fairlearn-assessment",
        "Fairness assessment",
        "Fairlearn",
        "https://fairlearn.org/main/user_guide/assessment/index.html",
        "ml.responsible-evaluation.fairness",
    ),
    _resource(
        "python-exceptions",
        "Errors and exceptions",
        "Python",
        "https://docs.python.org/3/tutorial/errors.html",
        "backend.python.exceptions",
    ),
    _resource(
        "docker-images",
        "Building images",
        "Docker",
        "https://docs.docker.com/get-started/docker-concepts/building-images/",
        "backend.deployment.containers",
        "devops.containers.images",
    ),
)


def validate(resources: tuple[Resource, ...] = RESOURCES, edges: tuple[Edge, ...] = EDGES) -> None:
    ids = set(nodes())
    topological(ids, edges)
    if len({r.id for r in resources}) != len(resources):
        raise ValueError("Duplicate resource identifier")
    for resource in resources:
        if not set(resource.topic_ids + resource.prerequisites) <= ids:
            raise ValueError("Invalid resource topic reference")
        if not resource.url.startswith("https://") or resource.minutes <= 0:
            raise ValueError("Invalid learning resource")


def snapshot() -> dict[str, object]:
    validate()
    return {
        "version": VERSION,
        "policy_version": POLICY,
        "nodes": nodes(),
        "edges": [asdict(e) for e in EDGES],
        "resources": [asdict(r) for r in RESOURCES],
        "shared_version": SHARED_VERSION,
        "shared_concepts": SHARED_CONCEPTS,
    }


def digest(value: object) -> str:
    return hashlib.sha256(
        json.dumps(value, sort_keys=True, separators=(",", ":"), default=str).encode()
    ).hexdigest()
