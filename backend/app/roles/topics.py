"""Versioned, observable topic definitions; these are assessment targets, not questions."""

from dataclasses import dataclass


@dataclass(frozen=True)
class Topic:
    id: str
    name: str
    aliases: tuple[str, ...]
    evidence: str
    version: str = "topics.v2"


# Explicit content is deliberately inspectable. Mention aliases establish exposure only.
_TOPICS: dict[str, tuple[tuple[str, str, tuple[str, ...], str], ...]] = {
    "backend.python": (
        (
            "state",
            "Python state",
            ("python", "mutable", "state"),
            "Explains mutation, scope, and safe state isolation.",
        ),
        (
            "exceptions",
            "Exception handling",
            ("exception", "error handling"),
            "Distinguishes failure handling from silently hiding exceptions.",
        ),
        (
            "performance",
            "Python performance",
            ("profiling", "complexity"),
            "Uses measurements and complexity to justify an optimization.",
        ),
    ),
    "backend.api-design": (
        (
            "contracts",
            "API contracts",
            ("api", "rest", "endpoint"),
            "Explains resource boundaries, request validation, and compatible responses.",
        ),
        (
            "idempotency",
            "Idempotency",
            ("idempotency", "retry"),
            "Handles repeated requests without duplicate side effects.",
        ),
        (
            "authorization",
            "Authorization",
            ("authorization", "authentication", "jwt"),
            "Checks resource ownership in addition to authentication.",
        ),
    ),
    "backend.databases": (
        (
            "indexes",
            "Database indexes",
            ("sql", "postgresql", "index", "database"),
            "Relates query plans and indexes to read/write costs.",
        ),
        (
            "transactions",
            "Transactions",
            ("transaction", "isolation", "deadlock"),
            "Explains transaction boundaries and concurrent consistency.",
        ),
        (
            "schema",
            "Schema design",
            ("schema", "migration"),
            "Justifies constraints and backward-compatible migrations.",
        ),
    ),
    "backend.frameworks": (
        (
            "dependencies",
            "Dependency injection",
            ("fastapi", "django", "dependency"),
            "Explains dependency scope and request lifecycle.",
        ),
        (
            "validation",
            "Request validation",
            ("pydantic", "validation"),
            "Separates input validation from business invariants.",
        ),
        (
            "middleware",
            "Middleware",
            ("middleware", "framework"),
            "Reasons about middleware ordering and error boundaries.",
        ),
    ),
    "backend.async": (
        (
            "blocking",
            "Blocking I/O",
            ("async", "await", "event loop"),
            "Distinguishes nonblocking I/O from CPU-bound execution.",
        ),
        (
            "cancellation",
            "Cancellation",
            ("timeout", "cancellation"),
            "Describes cleanup and deadlines during cancellation.",
        ),
        (
            "backpressure",
            "Backpressure",
            ("queue", "backpressure"),
            "Bounds work and prevents resource exhaustion.",
        ),
    ),
    "backend.system-design": (
        (
            "scaling",
            "Scaling",
            ("scaling", "load balancer"),
            "Identifies bottlenecks and validates capacity assumptions.",
        ),
        (
            "caching",
            "Caching",
            ("cache", "redis"),
            "Explains invalidation, freshness, and consistency trade-offs.",
        ),
        (
            "boundaries",
            "Service boundaries",
            ("service", "distributed"),
            "Explains ownership, failure boundaries, and communication contracts.",
        ),
    ),
    "backend.reliability": (
        (
            "retries",
            "Retry safety",
            ("retry", "circuit breaker"),
            "Bounds retries and avoids amplifying a failing dependency.",
        ),
        (
            "incidents",
            "Incident diagnosis",
            ("incident", "logging", "monitoring"),
            "Uses signals to distinguish symptoms from causes.",
        ),
        (
            "recovery",
            "Recovery",
            ("recovery", "backup"),
            "Defines and verifies safe recovery procedures.",
        ),
    ),
    "backend.deployment": (
        (
            "containers",
            "Container deployment",
            ("docker", "container"),
            "Explains reproducible images and runtime configuration.",
        ),
        (
            "rollouts",
            "Release rollout",
            ("deployment", "rollback"),
            "Verifies a release and defines rollback conditions.",
        ),
        (
            "secrets",
            "Deployment secrets",
            ("secret", "environment"),
            "Keeps secrets out of images, clients, and logs.",
        ),
    ),
    "ml.python": (
        (
            "arrays",
            "Array computation",
            ("python", "numpy", "pandas"),
            "Explains shapes, vectorization, and memory costs.",
        ),
        (
            "reproducibility",
            "Reproducibility",
            ("seed", "reproducibility"),
            "Identifies sources of nondeterminism and records experiments.",
        ),
        (
            "pipelines",
            "Training pipelines",
            ("pipeline",),
            "Explains data loading, batching, and controlled training execution.",
        ),
    ),
    "ml.fundamentals": (
        (
            "generalization",
            "Generalization",
            ("overfitting", "bias", "variance", "machine learning"),
            "Diagnoses train/test differences without assuming a cause.",
        ),
        (
            "regularization",
            "Regularization",
            ("regularization", "dropout"),
            "Justifies regularization and verifies its effect.",
        ),
        (
            "baselines",
            "Model baselines",
            ("classification", "regression", "baseline"),
            "Chooses a defensible baseline for the task.",
        ),
    ),
    "ml.preprocessing": (
        (
            "leakage",
            "Data leakage",
            ("leakage", "split"),
            "Keeps future and test information outside training transforms.",
        ),
        (
            "transforms",
            "Data transforms",
            ("normalization", "scaling", "encoding"),
            "Fits transforms on training data and handles missing values.",
        ),
        (
            "quality",
            "Data quality",
            ("dataset", "missing", "preprocessing"),
            "Audits labels, missingness, duplicates, and distribution changes.",
        ),
    ),
    "ml.evaluation": (
        (
            "metrics",
            "Evaluation metrics",
            ("f1", "precision", "recall", "bleu", "wer", "metric", "model evaluation"),
            "Relates metric choice and limitations to task errors.",
        ),
        (
            "imbalance",
            "Class imbalance",
            ("imbalance", "pr-auc", "roc"),
            "Explains why aggregate accuracy can hide important errors.",
        ),
        (
            "validation",
            "Model validation",
            ("validation", "cross-validation"),
            "Defines independent evaluation and error analysis.",
        ),
    ),
    "ml.deep-learning": (
        (
            "optimization",
            "Neural optimization",
            ("backpropagation", "gradient", "optimizer"),
            "Explains gradient updates and diagnoses unstable training.",
        ),
        (
            "architecture",
            "Neural architecture",
            ("cnn", "lstm", "transformer", "neural", "pytorch"),
            "Justifies architecture against input structure and constraints.",
        ),
        (
            "attention",
            "Attention",
            ("attention", "whisper"),
            "Explains attention inputs and computation without unsupported assumptions.",
        ),
    ),
    "ml.llm-systems": (
        (
            "adaptation",
            "Model adaptation",
            ("lora", "fine-tuning", "llm", "llms", "large language models"),
            "Explains adaptation parameters, resource costs, and validation.",
        ),
        (
            "retrieval",
            "Retrieval augmentation",
            ("rag", "embedding", "retrieval"),
            "Explains retrieval errors and grounded answer evaluation.",
        ),
        (
            "generation",
            "Generation reliability",
            ("prompt", "hallucination", "nllb"),
            "Bounds generation and tests unsupported outputs.",
        ),
    ),
    "ml.production": (
        (
            "inference",
            "Model inference",
            ("inference", "latency", "deployment"),
            "Measures inference bottlenecks and quality/cost trade-offs.",
        ),
        (
            "drift",
            "Model drift",
            ("drift", "monitoring"),
            "Separates data drift from demonstrated quality degradation.",
        ),
        (
            "releases",
            "Model releases",
            ("mlops", "retraining"),
            "Validates model versions and safe rollback.",
        ),
    ),
    "ml.responsible-evaluation": (
        (
            "fairness",
            "Fairness evaluation",
            ("fairness", "bias"),
            "Examines subgroup errors without unsupported fairness claims.",
        ),
        (
            "robustness",
            "Robustness",
            ("robustness", "adversarial"),
            "Tests perturbed inputs and identifies scope limitations.",
        ),
        (
            "privacy",
            "ML privacy",
            ("privacy", "consent"),
            "Explains consent, data minimization, and leakage risks.",
        ),
    ),
    "devops.linux": (
        (
            "processes",
            "Linux processes",
            ("linux", "process"),
            "Uses process and resource signals to diagnose a service.",
        ),
        (
            "permissions",
            "Permissions",
            ("permission", "user"),
            "Applies least privilege and checks access boundaries.",
        ),
        (
            "storage",
            "Linux storage",
            ("disk", "filesystem"),
            "Diagnoses capacity and I/O failures using measurements.",
        ),
    ),
    "devops.containers": (
        (
            "images",
            "Container images",
            ("docker", "image", "container"),
            "Explains reproducibility, image layers, and build context.",
        ),
        (
            "limits",
            "Container limits",
            ("memory", "cpu", "limit"),
            "Bounds resources and diagnoses termination causes.",
        ),
        (
            "networking",
            "Container networking",
            ("port", "network"),
            "Explains service reachability and network isolation.",
        ),
    ),
    "devops.cicd": (
        (
            "pipelines",
            "CI/CD pipelines",
            ("ci/cd", "pipeline", "github actions"),
            "Separates build, verification, and release stages.",
        ),
        (
            "artifacts",
            "Build artifacts",
            ("artifact", "build"),
            "Promotes the same verified artifact across environments.",
        ),
        (
            "rollbacks",
            "Deployment rollback",
            ("rollback", "release"),
            "Defines release checks and safe rollback triggers.",
        ),
    ),
    "devops.networking": (
        ("dns", "DNS", ("dns", "networking"), "Separates name resolution from transport failures."),
        (
            "http",
            "HTTP and TLS",
            ("http", "tls", "certificate"),
            "Diagnoses request paths and certificate boundaries.",
        ),
        (
            "routing",
            "Routing",
            ("routing", "firewall", "subnet"),
            "Traces connectivity through routes and access rules.",
        ),
    ),
    "devops.cloud": (
        (
            "availability",
            "Cloud availability",
            ("aws", "azure", "cloud", "region"),
            "Justifies failure-domain and availability choices.",
        ),
        (
            "identity",
            "Cloud identity",
            ("iam", "identity"),
            "Explains least-privilege identity and credential lifecycle.",
        ),
        (
            "capacity",
            "Cloud capacity",
            ("autoscaling", "capacity"),
            "Balances measured demand, scaling delay, and cost.",
        ),
    ),
    "devops.reliability": (
        (
            "slo",
            "Service objectives",
            ("slo", "sli", "sre"),
            "Connects measurable service objectives to user impact.",
        ),
        (
            "incidents",
            "Incident response",
            ("incident", "on-call"),
            "Prioritizes mitigation and verifies recovery.",
        ),
        (
            "resilience",
            "Resilience",
            ("failure", "recovery"),
            "Tests failure boundaries and recovery assumptions.",
        ),
    ),
    "devops.observability": (
        (
            "signals",
            "Observability signals",
            ("metrics", "logs", "traces"),
            "Connects signals across a request or failing component.",
        ),
        (
            "alerts",
            "Alert design",
            ("alert", "prometheus"),
            "Defines actionable alerts and avoids noisy thresholds.",
        ),
        (
            "diagnosis",
            "Operational diagnosis",
            ("grafana", "monitoring"),
            "Uses observations to test a root-cause hypothesis.",
        ),
    ),
    "devops.automation": (
        (
            "state",
            "Infrastructure state",
            ("terraform", "iac", "state"),
            "Explains desired state, drift, and state locking.",
        ),
        (
            "changes",
            "Infrastructure changes",
            ("ansible", "automation"),
            "Plans idempotent changes and validates their effect.",
        ),
        (
            "secrets",
            "Automation secrets",
            ("secret", "credential"),
            "Controls credential access during automated execution.",
        ),
    ),
}

DEPTH_ANCHORS = (
    "Recognizes the concept and its purpose.",
    "Applies it to a concrete example and explains the mechanism.",
    "Justifies alternatives and diagnoses an edge case.",
    "Validates a constrained failure or production trade-off with evidence.",
)

# Explicit aliases only; broad words are not evidence of ability.
_REVIEWED_ALIASES = {
    "backend.api-design.contracts": ("http", "openapi", "restful"),
    "backend.api-design.authorization": ("oauth", "rbac", "access control"),
    "backend.databases.indexes": ("postgres", "mysql", "query plan"),
    "ml.evaluation.metrics": ("cross-validation", "cross validation", "auc"),
    "ml.llm-systems.adaptation": ("peft", "qlora", "fine tuning"),
    "ml.llm-systems.retrieval": ("retrieval augmented generation", "vector search"),
    "devops.cicd.pipelines": ("github actions", "gitlab ci", "jenkins"),
    "devops.automation.state": ("infrastructure as code", "opentofu"),
    "devops.observability.signals": ("opentelemetry", "distributed tracing"),
}


def topics_for(competency_id: str) -> tuple[Topic, ...]:
    return tuple(
        Topic(
            f"{competency_id}.{slug}",
            name,
            (*aliases, *_REVIEWED_ALIASES.get(f"{competency_id}.{slug}", ())),
            evidence,
        )
        for slug, name, aliases, evidence in _TOPICS.get(competency_id, ())
    )
