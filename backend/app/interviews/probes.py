"""Inspectable technical probes: one authored core question and evidence target per topic.

These are hypothetical reference situations, not candidate claims or expert quality ratings.
Anchor groups describe technical relationships; no single display keyword is required.
"""

# core question, design focus, observable invariant, two complementary anchor groups
PROBES: dict[str, tuple[str, str, str, str]] = {
    "backend.python.state": (
        "How can appending to a default list in one Python call affect a later request?",
        "request-local state",
        "one request cannot change another request's data",
        "python|request|default;list|mutab|append|state|shar",
    ),
    "backend.python.exceptions": (
        (
            "How should a failed file read travel through a Python request handler without "
            "returning a false success?"
        ),
        "error propagation",
        "a failed read produces the intended error response",
        "exception|error|fail;handler|propagat|read|response|catch",
    ),
    "backend.python.performance": (
        (
            "How does scanning a collection for every lookup change total work as the "
            "collection grows?"
        ),
        "lookup performance",
        "lookup cost remains acceptable as the collection grows",
        "lookup|profil|complex|performance;scan|collection|grow|cpu|time",
    ),
    "backend.api-design.contracts": (
        (
            "How should an endpoint handle a new optional request field while older clients "
            "still use the original schema?"
        ),
        "client compatibility",
        "older clients still understand the response after a schema change",
        "client|schema|contract|endpoint;field|propert|compatib|validat|response|accept",
    ),
    "backend.api-design.idempotency": (
        (
            "A payment POST succeeds but its response is lost; how can the server recognize "
            "the client's retry without charging twice?"
        ),
        "payment retry handling",
        "repeating the same payment request creates only one charge",
        "payment|charge|retry|idempoten;repeat|twice|duplicat|durab|key|same|retain|retri|retry",
    ),
    "backend.api-design.authorization": (
        (
            "How should an API decide whether a signed-in user may read a document owned by "
            "someone else?"
        ),
        "resource access checks",
        "one user's session cannot read another user's document",
        "user|account|document|resource;owner|access|authoriz|permission|someone|another",
    ),
    "backend.databases.indexes": (
        (
            "How would a composite index serve a query that filters orders by customer and "
            "sorts by creation time?"
        ),
        "query access paths",
        "the query gains read performance without an unacceptable write cost",
        "index|btree|b-tree|query;plan|filter|sort|scan|selectiv|write|customer",
    ),
    "backend.databases.transactions": (
        (
            "Two purchases read the same stock count before either commits; how can their "
            "writes lose one decrement?"
        ),
        "concurrent database updates",
        "committed balances remain consistent and rolled-back changes stay invisible",
        (
            "transaction|stock|balance|quantity|account;concurr|commit|rollback|rolled|writ|"
            "cashier|updat|isolat"
        ),
    ),
    "backend.databases.schema": (
        "How can repeating a customer's address on every order create inconsistent updates?",
        "order and customer data ownership",
        "an address change cannot leave contradictory customer records",
        "schema|table|order|customer;address|constraint|normaliz|record|updat",
    ),
    "backend.frameworks.dependencies": (
        (
            "How does a request-scoped database dependency release its connection when an "
            "endpoint raises an exception?"
        ),
        "database connection lifetime",
        "connections are released on both successful and failed requests",
        "dependenc|connection;request|scop|close|releas|lifet|except",
    ),
    "backend.frameworks.validation": (
        "How should request validation handle a negative quantity before it reaches database code?",
        "input validation boundaries",
        "invalid quantities never reach the write path",
        "input|request|quantit|date;validat|negativ|invalid|boundar|reject",
    ),
    "backend.frameworks.middleware": (
        (
            "How does middleware order affect the response when an endpoint raises an error "
            "before setting headers?"
        ),
        "middleware ordering",
        "error responses retain the required headers",
        "middleware|header;order|error|response|except",
    ),
    "backend.async.blocking": (
        (
            "How does a blocking file read inside an async endpoint affect other requests on "
            "the event loop?"
        ),
        "blocking work in async handlers",
        "one slow file operation does not stall unrelated requests",
        "async|event|request;block|loop|file|stall|offload",
    ),
    "backend.async.cancellation": (
        (
            "What happens to a pending upstream request when its caller disconnects and the "
            "task is cancelled?"
        ),
        "cancellation and cleanup",
        "cancelled requests release resources without leaking unfinished work",
        "cancel|disconnect;task|cleanup|resource|upstream|pending",
    ),
    "backend.async.backpressure": (
        "How does a bounded queue change what happens when incoming jobs exceed worker capacity?",
        "overload handling",
        "traffic bursts cannot create an unbounded backlog",
        "queue|job|worker|backpressure;bound|overload|capacity|backlog|rate",
    ),
    "backend.system-design.scaling": (
        (
            "How can adding web workers leave throughput unchanged when every worker waits for "
            "the same database pool?"
        ),
        "shared bottlenecks",
        "additional capacity improves throughput at the actual bottleneck",
        "worker|throughput|scal|capacity|traffic;bottleneck|database|pool|wait|traffic",
    ),
    "backend.system-design.caching": (
        "How can a price update and a concurrent cache read leave users seeing a stale value?",
        "cache freshness",
        "a completed price update becomes visible within the agreed freshness window",
        "cache|caching;stale|fresh|invalidat|expir|price|updat",
    ),
    "backend.system-design.boundaries": (
        (
            "How should orders and billing exchange data when each module owns a different "
            "part of the workflow?"
        ),
        "module interfaces",
        "a module rejects an upstream payload that violates its interface",
        (
            "module|boundar|service|component|upstream|billing;interface|contract|payload|"
            "protocol|owner|order|evolv|reject"
        ),
    ),
    "backend.reliability.retries": (
        "How can a timed-out remote write still succeed, and what does that imply for retrying it?",
        "uncertain write outcomes",
        "retries do not multiply a write that already succeeded",
        "retry|retri|timeout|timed|remote|uncertain;write|succeed|remote|duplicat|outcome",
    ),
    "backend.reliability.incidents": (
        (
            "Which sequence of events would you reconstruct when errors rise immediately after "
            "a release?"
        ),
        "release incident triage",
        "a mitigation actually reduces customer-visible failures",
        "incident|error|fail;release|triage|event|mitigat|customer",
    ),
    "backend.reliability.recovery": (
        (
            "How would an application resume serving correct data after restoring its database "
            "from a backup?"
        ),
        "restore and recovery",
        "restored data and application state meet the recovery target",
        "backup|restor|recover;data|state|target|drill|serv",
    ),
    "backend.deployment.containers": (
        (
            "How can an image's entrypoint behave differently from starting the same "
            "application in a developer shell?"
        ),
        "container startup",
        "the image starts reliably without a developer's local environment",
        "container|image|entrypoint;start|shell|environment|exit",
    ),
    "backend.deployment.rollouts": (
        (
            "How can a database column change break older instances during a rolling "
            "application deployment?"
        ),
        "deployment compatibility",
        "old and new instances can coexist during the rollout",
        "rollout|deploy|instance;column|compatib|old|migration|roll",
    ),
    "backend.deployment.secrets": (
        (
            "How should a running container obtain a credential without including it in the "
            "built image?"
        ),
        "runtime credentials",
        "credentials do not appear in image layers or application logs",
        "secret|credential;runtime|container|image|log|inject",
    ),
    "ml.python.arrays": (
        "How does adding arrays shaped (8, 1) and (1, 5) determine the shape of the result?",
        "array dimensions",
        "broadcasting produces the intended batch shape",
        "array|broadcast|dimension|shape;batch|shape|dimension|add|axis|assert",
    ),
    "ml.python.reproducibility": (
        "How can identical training code and data produce different results across two runs?",
        "reproducible training",
        "another run can reproduce the result within a stated tolerance",
        "reproduc|training|run;seed|version|differ|determin|toleran",
    ),
    "ml.python.pipelines": (
        (
            "How can a preprocessing step applied during training but omitted at inference "
            "change predictions?"
        ),
        "training and serving transforms",
        "the same raw input receives equivalent transforms in training and serving",
        "pipeline|preprocess|transform;training|serv|infer|equival|predict",
    ),
    "ml.fundamentals.generalization": (
        "Why can a classifier fit its training examples well while failing on held-out examples?",
        "generalization",
        "the model improves on unseen data rather than only memorizing training rows",
        "generali|training|classifier;held|unseen|overfit|memor|test|fit",
    ),
    "ml.fundamentals.regularization": (
        (
            "How does a penalty on large weights change the objective used to fit a model to "
            "noisy examples?"
        ),
        "regularization strength",
        "the chosen penalty improves held-out performance without excessive underfitting",
        "regulariz|penalt|weight;nois|objective|fit|strength|held",
    ),
    "ml.fundamentals.baselines": (
        (
            "How would a simple predictor help establish whether a complex classifier adds "
            "useful value?"
        ),
        "baseline comparisons",
        "the complex model improves on a relevant simple predictor",
        "baseline|simple|predictor;complex|compar|improv|value|classif",
    ),
    "ml.preprocessing.leakage": (
        (
            "How can fitting a scaler before separating training and test rows make the test "
            "result misleading?"
        ),
        "preprocessing information boundaries",
        "held-out rows cannot influence a fitted preprocessing step",
        "leak|scaler|preprocess|fitted;split|held|test|training|information|row",
    ),
    "ml.preprocessing.transforms": (
        (
            "What should a fitted categorical transform do when an inference row contains a "
            "category absent from training?"
        ),
        "unseen categories",
        "previously unseen categories produce a defined and consistent encoding",
        "categor|encod|transform;unseen|unknown|absent|training|infer",
    ),
    "ml.preprocessing.quality": (
        "How can duplicate rows and missing labels distort the training and evaluation datasets?",
        "dataset quality checks",
        "duplicate examples and missing labels are handled without contaminating evaluation",
        "dataset|data|row|sample;duplicat|missing|label|quality|contamin",
    ),
    "ml.evaluation.metrics": (
        (
            "How can two classifiers have equal accuracy but very different costs from missed "
            "positive cases?"
        ),
        "classification metrics",
        "the chosen metric reflects the cost of missed positives",
        "metric|classif|accuracy;positive|recall|precision|cost|miss",
    ),
    "ml.evaluation.imbalance": (
        (
            "Why can predicting the majority class look accurate when only one percent of "
            "samples are positive?"
        ),
        "rare-class evaluation",
        "rare positive cases remain visible in evaluation",
        "imbalanc|rare|class|positive;majority|percent|resampl|weight|evaluat",
    ),
    "ml.evaluation.validation": (
        (
            "How can rows from the same person in training and validation make performance "
            "look better than it is?"
        ),
        "validation splits",
        "records from the same person cannot cross the evaluation boundary",
        "validation|split|record;person|group|training|boundar|cross",
    ),
    "ml.deep-learning.optimization": (
        (
            "How can increasing the learning rate cause training loss to oscillate instead of "
            "decreasing?"
        ),
        "training stability",
        "the training update remains stable across batches",
        "optim|training|learning;loss|rate|gradient|batch|oscillat|stabil",
    ),
    "ml.deep-learning.architecture": (
        (
            "How should a sequence model distinguish real tokens from padding when processing "
            "variable-length inputs?"
        ),
        "variable-length sequence processing",
        "padding cannot alter the representation of real input tokens",
        "architect|sequence|token;pad|mask|length|represent",
    ),
    "ml.deep-learning.attention": (
        (
            "How can attention make information from an earlier token available when "
            "processing the current token?"
        ),
        "token context",
        "the model uses permitted context without accessing future tokens",
        "attention|token;context|earlier|future|query|key|weight",
    ),
    "ml.llm-systems.adaptation": (
        (
            "How can training low-rank adapters change a transformer's outputs while its "
            "original weights stay frozen?"
        ),
        "domain adaptation",
        "adaptation improves domain examples without unacceptable regressions elsewhere",
        "adapt|transformer|weight|parameter;low-rank|adapter|frozen|training|memory|domain|updat",
    ),
    "ml.llm-systems.retrieval": (
        (
            "How can a highly ranked retrieved passage still fail to support the answer a "
            "language model generates?"
        ),
        "retrieval relevance and support",
        "the generated claim is supported by the retrieved evidence",
        "retriev|passage|document;rank|support|relevan|evidence|rerank",
    ),
    "ml.llm-systems.generation": (
        (
            "How can a language model produce a fluent answer that is unsupported by the "
            "supplied context?"
        ),
        "grounded generation",
        "unsupported generated claims are detected before the answer is presented",
        "generat|language|model;context|claim|ground|unsupported|fluent",
    ),
    "ml.production.inference": (
        (
            "How does request queueing contribute to prediction latency when inference workers "
            "are saturated?"
        ),
        "inference throughput",
        "prediction latency stays within its target during realistic load",
        "infer|predict|worker;queue|latency|saturat|batch|throughput",
    ),
    "ml.production.drift": (
        "How can predictions change after deployment even when the model version stays fixed?",
        "production distribution changes",
        "monitoring separates feature changes from a broken preprocessing path",
        "drift|distribut|feature|prediction;monitor|chang|production|deploy|version|preprocess",
    ),
    "ml.production.releases": (
        (
            "How can a replacement model improve aggregate metrics while making predictions "
            "worse for one customer segment?"
        ),
        "model rollout decisions",
        "the release preserves required performance for each important segment",
        "model|release|rollout;segment|replacement|aggregate|staged|perform",
    ),
    "ml.responsible-evaluation.fairness": (
        "How can an acceptable overall error rate hide much worse outcomes for a particular group?",
        "group-level evaluation",
        "important groups are evaluated without overstating conclusions from small samples",
        "fair|group|subgroup;error|outcome|evaluat|sample|dispar",
    ),
    "ml.responsible-evaluation.robustness": (
        "How can a small change to an input cause a large change in a model's prediction?",
        "input perturbations",
        "predictions remain appropriate under the input changes the system should tolerate",
        "robust|input|perturb;chang|predict|tolerat|adversar",
    ),
    "ml.responsible-evaluation.privacy": (
        (
            "How can retaining names and contact details in a training corpus expose "
            "information the model does not need?"
        ),
        "training-data minimization",
        "unnecessary personal fields are excluded from the training path",
        "privacy|personal|contact|name;training|corpus|retain|minimiz|exclud",
    ),
    "devops.linux.processes": (
        "How does a service supervisor decide what to do when a Linux process exits repeatedly?",
        "service restarts",
        "a crash loop is detected without hiding its original failure",
        "process|service|supervisor;exit|restart|crash|signal|status",
    ),
    "devops.linux.permissions": (
        "What determines whether a service account can read a file owned by another account?",
        "file access permissions",
        "the intended service user can read the file without granting unnecessary access",
        "file|account|uid|service;read|mode|bit|owner|group|permission|chmod",
    ),
    "devops.linux.storage": (
        "How can a service fail to create a file even when the disk appears to have free space?",
        "filesystem capacity",
        "the service can create files after the underlying space or inode issue is resolved",
        "storage|disk|filesystem|file;space|inode|full|creat|capacity|write",
    ),
    "devops.containers.images": (
        (
            "How does changing the order of dependency installation and source copying affect "
            "Docker build-cache reuse?"
        ),
        "container build layers",
        "a source-only edit reuses dependencies without including stale application code",
        "image|docker|build;layer|cache|dependenc|source|digest|tag",
    ),
    "devops.containers.limits": (
        "How can a container be killed for exceeding memory while its host still has spare RAM?",
        "container resource limits",
        "the container remains within its memory allowance during expected bursts",
        "container|pod|cgroup;memory|ram|oom|limit|allowance|kill",
    ),
    "devops.containers.networking": (
        (
            "Why does connecting to localhost inside one container not reach a service in a "
            "second container?"
        ),
        "container-to-container traffic",
        "one container reaches the intended service without relying on a shared loopback",
        "container|network;localhost|loopback|connect|service|address",
    ),
    "devops.cicd.pipelines": (
        "How should a failed test job affect the dependency chain leading to a deployment job?",
        "pipeline gates",
        "a failed required check prevents deployment",
        "pipeline|job|cicd;test|deploy|gate|check|dependenc",
    ),
    "devops.cicd.artifacts": (
        (
            "How can rebuilding the same commit in two environments produce different "
            "deployable binaries?"
        ),
        "artifact promotion",
        "the tested artifact is the same artifact deployed to production",
        "artifact|binary|binar|commit;build|promot|immutab|environ|deploy",
    ),
    "devops.cicd.rollbacks": (
        (
            "How can reverting application code leave a release broken after its database "
            "schema has changed?"
        ),
        "rollback compatibility",
        "the rollback restores service without making stored data unreadable",
        "rollback|revert|release;schema|database|compatib|data|code",
    ),
    "devops.networking.dns": (
        "How can the same hostname resolve to different addresses inside and outside a container?",
        "name resolution",
        "the workload uses the intended resolver and receives a usable service address",
        "dns|hostname|resolver;resolv|address|cache|container|record",
    ),
    "devops.networking.http": (
        (
            "How does an HTTPS client check that a server certificate belongs to the requested "
            "hostname?"
        ),
        "TLS identity and trust",
        "the handshake accepts the intended server and rejects an invalid certificate",
        "http|tls|certificate|handshake;hostname|trust|chain|client|server|valid",
    ),
    "devops.networking.routing": (
        (
            "How can a service accept local connections while traffic from another subnet "
            "cannot reach it?"
        ),
        "cross-subnet connectivity",
        "the required network path works without opening unrelated access",
        "rout|subnet|network;firewall|reach|traffic|path|connect",
    ),
    "devops.cloud.availability": (
        (
            "How does losing one availability zone affect a service whose application and "
            "database depend on that zone?"
        ),
        "zone failure tolerance",
        "the service meets its availability target when a zone becomes unreachable",
        "availab|zone;fail|redundan|database|unreach|service",
    ),
    "devops.cloud.identity": (
        (
            "How should a workload obtain permission to access one storage bucket without "
            "inheriting administrator access?"
        ),
        "workload identity",
        "the workload can access the required bucket but no unrelated resources",
        "identity|workload|bucket;permission|access|credential|admin|privilege",
    ),
    "devops.cloud.capacity": (
        (
            "How does a delayed autoscaling response affect a workload that saturates during a "
            "short traffic peak?"
        ),
        "capacity under bursts",
        "capacity responds to demand without exceeding the service's latency target",
        "capacity|autoscal|instance|workload;peak|saturat|demand|traffic|latency",
    ),
    "devops.reliability.slo": (
        (
            "How can a service meet its uptime target while still breaching a user-facing "
            "latency objective?"
        ),
        "service objectives and release risk",
        "the indicator reflects the user experience the objective promises",
        "slo|objective|budget;latency|error|uptime|user|release|breach",
    ),
    "devops.reliability.incidents": (
        (
            "Which incident timeline would you reconstruct when several alerts fire during the "
            "same customer outage?"
        ),
        "incident prioritization",
        "the selected mitigation reduces customer impact rather than only silencing alerts",
        "incident|outage|alert;customer|impact|timeline|triage|mitigat",
    ),
    "devops.reliability.resilience": (
        "How can one failing dependency consume resources needed by otherwise healthy requests?",
        "dependency failure isolation",
        "a failed dependency cannot exhaust unrelated request capacity",
        "resilien|dependenc|fail;isolat|resource|timeout|exhaust|healthy",
    ),
    "devops.observability.signals": (
        (
            "How would you connect a slow request's trace with the logs and metrics recorded "
            "during the same interval?"
        ),
        "correlated service signals",
        "a request can be followed across components through correlated traces and logs",
        "observab|trace|log|metric;signal|correlat|identifier|request|component",
    ),
    "devops.observability.alerts": (
        "Why can an alert that fires on every brief fluctuation fail to help an on-call engineer?",
        "actionable alert thresholds",
        "the alert catches sustained user impact without repeatedly paging on harmless noise",
        "alert|page|paging;noise|threshold|impact|fluctuat|action|sustain",
    ),
    "devops.observability.diagnosis": (
        (
            "How can requests spend longer waiting for a downstream service while CPU "
            "utilization stays low?"
        ),
        "request latency",
        "the investigation distinguishes downstream waits from local compute saturation",
        (
            "latency|slow|delay|request|response;cpu|processor|wait|downstream|upstream|pool|"
            "trace|queue"
        ),
    ),
    "devops.automation.state": (
        (
            "How does an infrastructure tool detect a resource changed manually after its last "
            "recorded apply?"
        ),
        "infrastructure state reconciliation",
        "a plan accounts for observed drift without overwriting an unrelated change",
        "infrastructure|state|resource;drift|reconcil|manual|apply|plan|record",
    ),
    "devops.automation.changes": (
        (
            "How can an infrastructure plan propose deleting a live resource after a "
            "configuration change?"
        ),
        "infrastructure change review",
        "review catches an unintended deletion before the plan is applied",
        "infrastructure|plan|config;delet|change|review|apply|resource",
    ),
    "devops.automation.secrets": (
        (
            "How should a provisioning job receive a short-lived credential without recording "
            "it in configuration history?"
        ),
        "automation credentials",
        "the job gets the required secret without leaking it into state or logs",
        "secret|credential;provision|job|state|log|history|short",
    ),
}
