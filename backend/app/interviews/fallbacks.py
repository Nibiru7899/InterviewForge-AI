"""Concrete, hypothetical scenarios for offline assessment objectives.

These are reference situations, not assertions about a candidate's experience.
The four methods test different evidence; changing wording alone is not novelty.
"""

from app.interviews.probes import PROBES

# Versioned, approved technical follow-ups for the observed ML failure. These
# are hypothetical probes, not assertions about the candidate's implementation.
FOLLOWUP_VERSION = "technical-followups.v1"
FOLLOWUPS = {
    "ml.fundamentals.baselines": {
        "mechanism": (
            "For that baseline comparison, how does the training class distribution "
            "determine a majority-class predictor's output on held-out examples?"
        ),
        "decision": (
            "For your proposed baseline comparison, which observed per-class result "
            "would justify choosing a simple classifier over the complex model?"
        ),
        "validation": (
            "For your proposed baseline comparison, what controlled test would compare "
            "both classifiers on identical held-out cases without training leakage?"
        ),
    },
    "ml.fundamentals.generalization": {
        "mechanism": (
            "For that generalization gap, how would increasing training-set size change "
            "the training and held-out learning curves if overfitting is the cause?"
        ),
        "decision": (
            "For that generalization gap, which observed learning-curve result would "
            "make you prefer regularization over increasing model capacity?"
        ),
        "validation": (
            "For that generalization gap, what controlled test would distinguish "
            "overfitting from leakage while keeping the held-out examples independent?"
        ),
    },
    "ml.evaluation.metrics": {
        "mechanism": (
            "For your classifier evaluation, how do false negatives and false positives "
            "affect precision and recall differently?"
        ),
        "decision": (
            "For your classifier evaluation, which missed-positive cost would make "
            "you prefer recall over accuracy when selecting a threshold?"
        ),
        "validation": (
            "For your classifier evaluation, what controlled test would verify that "
            "a threshold change improves recall without hiding false-positive costs?"
        ),
    },
}

SCENARIOS: dict[str, tuple[str, str]] = {
    "backend.python.state": (
        "Two requests share a mutable default list",
        "a fresh list per call versus shared state",
    ),
    "backend.python.exceptions": (
        "A file read raises an exception and the request still returns success",
        "propagating a typed error versus silently returning an empty result",
    ),
    "backend.python.performance": (
        "An endpoint loops over every record for each lookup",
        "an indexed lookup versus repeatedly scanning the collection",
    ),
    "backend.api-design.contracts": (
        "A client sends an unknown field to an existing endpoint",
        "rejecting invalid input versus accepting backward-compatible optional fields",
    ),
    "backend.api-design.authorization": (
        "A signed-in user requests another user's document ID",
        "checking ownership server-side versus trusting the supplied owner ID",
    ),
    "backend.frameworks.dependencies": (
        "A request needs a database connection that must close on failure",
        "a request-scoped dependency versus a shared global connection",
    ),
    "backend.frameworks.validation": (
        "A request contains a negative quantity and an invalid date",
        "boundary validation versus checking only inside database code",
    ),
    "backend.frameworks.middleware": (
        "An endpoint raises an error before the response headers are set",
        "outer middleware versus endpoint-local error handling",
    ),
    "backend.async.blocking": (
        "An async endpoint calls a blocking file read",
        "thread offloading versus blocking the event loop",
    ),
    "backend.async.cancellation": (
        "A client disconnects while a request waits for a remote service",
        "cancelling unfinished work versus allowing it to continue",
    ),
    "backend.async.backpressure": (
        "Requests arrive faster than a worker can process them",
        "a bounded queue versus unbounded task creation",
    ),
    "backend.system-design.scaling": (
        "Traffic doubles and database connections reach their limit",
        "adding web workers versus removing the shared database bottleneck",
    ),
    "backend.system-design.caching": (
        "A cached product price remains unchanged after an update",
        "explicit invalidation versus a short expiry",
    ),
    "backend.system-design.boundaries": (
        "Orders and billing update related data in one workflow",
        "a module boundary versus a separately deployed service",
    ),
    "backend.reliability.retries": (
        "A remote write times out after possibly succeeding",
        "an idempotent retry versus blindly repeating the write",
    ),
    "backend.reliability.incidents": (
        "Error rates rise immediately after a release",
        "comparing recent changes versus changing unrelated settings",
    ),
    "backend.reliability.recovery": (
        "A backup exists but nobody has restored it",
        "a verified restore drill versus trusting backup completion logs",
    ),
    "backend.deployment.containers": (
        "An application works locally but its container exits on startup",
        "an explicit entrypoint versus relying on a developer shell",
    ),
    "backend.deployment.rollouts": (
        "A release changes a column still read by older application instances",
        "an expand-contract migration versus an immediate destructive change",
    ),
    "backend.deployment.secrets": (
        "An application needs a credential in a production container",
        "runtime secret injection versus baking it into an image",
    ),
    "ml.python.arrays": (
        "An array operation produces the wrong shape after broadcasting",
        "explicit axis handling versus implicit broadcasting",
    ),
    "ml.python.reproducibility": (
        "Two training runs on the same data produce different metrics",
        "recording seeds and versions versus recording only the final score",
    ),
    "ml.python.pipelines": (
        "Training and inference apply different preprocessing steps",
        "one versioned pipeline versus separate ad hoc transforms",
    ),
    "ml.fundamentals.generalization": (
        "Training accuracy is high but held-out accuracy is low",
        "simplifying the model versus increasing its capacity",
    ),
    "ml.fundamentals.regularization": (
        "A model fits noise in a small training set",
        "regularization versus collecting more representative examples",
    ),
    "ml.fundamentals.baselines": (
        "A complex model has no comparison against a simple predictor",
        "a majority-class baseline versus evaluating only the complex model",
    ),
    "ml.preprocessing.transforms": (
        "A test example has a category absent from training",
        "an explicit unknown-category encoding versus failing the transform",
    ),
    "ml.preprocessing.quality": (
        "Duplicate samples and missing labels appear in a dataset",
        "auditing and deduplicating versus training without inspection",
    ),
    "ml.evaluation.metrics": (
        "A binary classifier misses costly positive cases",
        "recall-sensitive evaluation versus accuracy alone",
    ),
    "ml.evaluation.imbalance": (
        "Only one percent of examples belong to the positive class",
        "class weighting versus resampling",
    ),
    "ml.evaluation.validation": (
        "Records from one person appear in both training and validation",
        "group-based splitting versus random row splitting",
    ),
    "ml.deep-learning.optimization": (
        "Training loss becomes unstable after increasing the learning rate",
        "reducing the learning rate versus adding more layers",
    ),
    "ml.deep-learning.architecture": (
        "A neural model receives variable-length sequences",
        "masked sequence processing versus treating padding as real input",
    ),
    "ml.deep-learning.attention": (
        "A sequence model needs information from a distant token",
        "attention-based context versus a fixed local window",
    ),
    "ml.llm-systems.adaptation": (
        "A pretrained model needs to follow a narrow domain vocabulary",
        "parameter-efficient adaptation versus full fine-tuning",
    ),
    "ml.llm-systems.retrieval": (
        "A retrieved passage is relevant but does not support the generated claim",
        "evidence-grounded generation versus trusting retrieval rank alone",
    ),
    "ml.llm-systems.generation": (
        "A model returns a confident answer unsupported by its context",
        "output validation versus trusting fluent wording",
    ),
    "ml.production.inference": (
        "Prediction latency grows as incoming requests queue",
        "batching requests versus scaling inference workers",
    ),
    "ml.production.drift": (
        "Input distributions change after a model is deployed",
        "monitoring feature drift versus relying only on old validation scores",
    ),
    "ml.production.releases": (
        "A replacement model performs worse on one important segment",
        "a staged release versus replacing every prediction immediately",
    ),
    "ml.responsible-evaluation.fairness": (
        "Overall performance hides different error rates across groups",
        "group-specific evaluation versus aggregate accuracy alone",
    ),
    "ml.responsible-evaluation.robustness": (
        "Small input changes cause large prediction changes",
        "controlled perturbation tests versus clean examples alone",
    ),
    "ml.responsible-evaluation.privacy": (
        "Training examples contain names and contact information",
        "data minimization versus retaining every raw field",
    ),
    "devops.linux.processes": (
        "A Linux service exits and its supervisor restarts it repeatedly",
        "inspecting exit status and logs versus increasing restart frequency",
    ),
    "devops.linux.storage": (
        "A service cannot write because its filesystem is full",
        "identifying disk usage versus deleting unrelated files",
    ),
    "devops.containers.limits": (
        "A container is killed while its host still has free memory",
        "checking its memory limit versus assuming the host ran out",
    ),
    "devops.containers.networking": (
        "Two containers cannot connect using localhost",
        "service-name networking versus assuming a shared loopback interface",
    ),
    "devops.cicd.pipelines": (
        "A pipeline deploys code even when its tests fail",
        "gating deployment on verified checks versus running checks after release",
    ),
    "devops.cicd.artifacts": (
        "Two environments build different binaries from the same commit",
        "promoting one immutable artifact versus rebuilding in each environment",
    ),
    "devops.cicd.rollbacks": (
        "A release causes errors and also changes the database schema",
        "a compatibility-aware rollback versus reverting only the application",
    ),
    "devops.networking.dns": (
        "A hostname resolves differently inside and outside a container",
        "checking the active resolver versus changing the application port",
    ),
    "devops.networking.http": (
        "An HTTPS request fails certificate verification",
        "checking certificate names and trust versus disabling verification",
    ),
    "devops.networking.routing": (
        "A service is reachable locally but not from another subnet",
        "checking routes and firewall rules versus restarting the service",
    ),
    "devops.cloud.availability": (
        "A single availability zone becomes unreachable",
        "multi-zone redundancy versus a larger instance in the same zone",
    ),
    "devops.cloud.identity": (
        "A workload needs access to one storage bucket",
        "a least-privilege workload identity versus a shared administrator credential",
    ),
    "devops.cloud.capacity": (
        "A workload grows and instances saturate during peak hours",
        "measured autoscaling versus permanently oversized capacity",
    ),
    "devops.reliability.slo": (
        "A service is available but many responses are too slow",
        "a latency service objective versus uptime alone",
    ),
    "devops.reliability.incidents": (
        "Several alerts fire during a customer-visible outage",
        "triaging customer impact versus changing every alerted component",
    ),
    "devops.reliability.resilience": (
        "One dependency fails while the rest of a service is healthy",
        "bounded timeouts and isolation versus waiting indefinitely",
    ),
    "devops.observability.signals": (
        "An endpoint slows down without a clear error message",
        "correlating metrics logs and traces versus one signal alone",
    ),
    "devops.observability.alerts": (
        "An alert fires repeatedly without requiring action",
        "an actionable impact threshold versus alerting on every fluctuation",
    ),
    "devops.observability.diagnosis": (
        "Latency rises but CPU usage remains low",
        "tracing waits and dependencies versus adding CPU immediately",
    ),
    "devops.automation.state": (
        "An infrastructure resource was changed outside its configuration",
        "reconciling drift versus blindly applying stale state",
    ),
    "devops.automation.changes": (
        "An infrastructure plan would delete a production resource",
        "reviewing a plan before apply versus applying without inspection",
    ),
    "devops.automation.secrets": (
        "A provisioning job needs a credential",
        "short-lived secret injection versus storing it in configuration history",
    ),
}

# Previously rendered in a second template block in application/interviews.py.
SCENARIOS.update(
    {
        "ml.preprocessing.leakage": (
            "A scaler is fitted before training and test rows are separated",
            "",
        ),
        "backend.databases.schema": ("An order table repeats customer addresses across rows", ""),
        "backend.databases.transactions": (
            "Two purchases read the same remaining stock before either writes",
            "",
        ),
        "backend.api-design.idempotency": (
            "A client retries a payment after losing the first response",
            "",
        ),
        "devops.linux.permissions": (
            "A service account cannot read a file owned by another account",
            "",
        ),
        "backend.databases.indexes": (
            "A query filters orders by customer and sorts by creation time",
            "",
        ),
        "devops.containers.images": (
            "A source-only edit causes all Docker build steps to run again",
            "",
        ),
    }
)


def scenario_prompts(
    topic_id: str, topic_name: str, scenario: str = "normal_operation"
) -> dict[str, str] | None:
    if topic_id not in SCENARIOS:
        return None
    setup, _choices = SCENARIOS[topic_id]
    core, focus, invariant, _anchors = PROBES[topic_id]
    if topic_id in {"ml.fundamentals.baselines", "ml.evaluation.metrics"}:
        setups = {
            "ml.fundamentals.baselines": {
                "normal_operation": (
                    "A learned classifier is compared with a majority-class predictor "
                    "on held-out predictions"
                ),
                "edge_case": (
                    "A learned classifier is compared with a majority-class predictor "
                    "on held-out predictions with 99% negative training labels"
                ),
                "changed_constraints": (
                    "Class proportions change after deployment; a learned classifier "
                    "is compared with a majority-class predictor on held-out predictions"
                ),
            },
            "ml.evaluation.metrics": {
                "normal_operation": (
                    "A classifier's precision and recall reflect different error costs"
                ),
                "edge_case": (
                    "A classifier predicts no positives, so precision has a zero denominator"
                ),
                "changed_constraints": (
                    "The cost of false negatives doubles for a classifier evaluated by recall"
                ),
            },
        }
        setup = setups[topic_id][scenario]
        # Keep the selected condition in the actual probe for every evidence method.
        core = f"{setup}. {core}"
    return {
        "mechanism": core,
        "decision": (
            f"{setup}. What two plausible approaches would you compare for {focus}, "
            "and which constraint would decide between them?"
        ),
        "diagnosis": (
            f"{setup}. What evidence about {focus} would help you distinguish two plausible causes?"
        ),
        "validation": (
            f"{setup}. What test would demonstrate that {invariant}, "
            "including a case that should fail?"
        ),
    }
