from dataclasses import dataclass

from app.roles.topics import DEPTH_ANCHORS, Topic, topics_for


@dataclass(frozen=True)
class CompetencyDefinition:
    id: str
    name: str
    definition: str
    importance: float
    expected_evidence: tuple[str, ...]
    rubric_anchors: tuple[str, ...]
    prerequisites: tuple[str, ...]
    question_families: tuple[str, ...]
    version: str = "v2.0"
    target_mastery: float = 0.70
    minimum_independent_evidence: int = 2
    subtopics: tuple[Topic, ...] = ()
    difficulty_anchors: tuple[str, ...] = DEPTH_ANCHORS
    target_version: str = "early-career.v1"


@dataclass(frozen=True)
class RoleDefinition:
    id: str
    name: str
    version: str
    active: bool
    competencies: tuple[CompetencyDefinition, ...]


def _competency(
    role: str, slug: str, name: str, weight: float, families: tuple[str, ...]
) -> CompetencyDefinition:
    prerequisites = {
        "backend.frameworks": ("backend.python", "backend.api-design"),
        "backend.async": ("backend.python",),
        "backend.system-design": ("backend.api-design", "backend.databases"),
        "backend.reliability": ("backend.system-design",),
        "backend.deployment": ("backend.frameworks",),
        "ml.preprocessing": ("ml.python",),
        "ml.evaluation": ("ml.fundamentals",),
        "ml.deep-learning": ("ml.fundamentals",),
        "ml.llm-systems": ("ml.deep-learning",),
        "ml.production": ("ml.evaluation",),
        "ml.responsible-evaluation": ("ml.evaluation",),
        "devops.containers": ("devops.linux",),
        "devops.cicd": ("devops.linux",),
        "devops.cloud": ("devops.networking",),
        "devops.reliability": ("devops.cloud",),
        "devops.observability": ("devops.reliability",),
        "devops.automation": ("devops.cloud",),
    }.get(f"{role}.{slug}", ())
    return CompetencyDefinition(
        id=f"{role}.{slug}",
        name=name,
        definition=(f"{name}: " + " ".join(item.evidence for item in topics_for(f"{role}.{slug}"))),
        importance=weight,
        expected_evidence=tuple(item.evidence for item in topics_for(f"{role}.{slug}")),
        rubric_anchors=DEPTH_ANCHORS,
        prerequisites=prerequisites,
        question_families=families,
        target_mastery=round(0.55 + 0.30 * weight, 2),
        subtopics=topics_for(f"{role}.{slug}"),
    )


BACKEND = RoleDefinition(
    id="backend-engineer",
    name="Backend Engineer",
    version="v2.0",
    active=True,
    competencies=(
        _competency("backend", "python", "Python and programming", 0.90, ("code_reasoning",)),
        _competency("backend", "api-design", "API design", 1.00, ("api_scenario",)),
        _competency("backend", "databases", "SQL and databases", 0.90, ("query_reasoning",)),
        _competency("backend", "frameworks", "Backend frameworks", 0.85, ("framework_design",)),
        _competency("backend", "async", "Concurrency and async", 0.75, ("async_debugging",)),
        _competency("backend", "system-design", "System design", 0.75, ("scaling_scenario",)),
        _competency("backend", "reliability", "Reliability", 0.75, ("incident_response",)),
        _competency(
            "backend", "deployment", "Docker and deployment", 0.60, ("deployment_scenario",)
        ),
    ),
)

ML = RoleDefinition(
    id="ai-ml-engineer",
    name="AI / ML Engineer",
    version="v2.0",
    active=True,
    competencies=(
        _competency("ml", "python", "Python", 0.90, ("code_reasoning",)),
        _competency("ml", "fundamentals", "ML fundamentals", 1.00, ("model_reasoning",)),
        _competency("ml", "preprocessing", "Data preprocessing", 0.85, ("data_scenario",)),
        _competency("ml", "evaluation", "Model evaluation", 0.95, ("metric_reasoning",)),
        _competency("ml", "deep-learning", "Deep learning", 0.70, ("architecture_reasoning",)),
        _competency("ml", "llm-systems", "LLM and GenAI systems", 0.75, ("llm_scenario",)),
        _competency("ml", "production", "Production ML", 0.70, ("mlops_scenario",)),
        _competency(
            "ml", "responsible-evaluation", "Responsible evaluation", 0.60, ("risk_scenario",)
        ),
    ),
)

DEVOPS = RoleDefinition(
    id="devops-sre-engineer",
    name="DevOps / Cloud / SRE Engineer",
    version="v2.0",
    active=True,
    competencies=(
        _competency("devops", "linux", "Linux", 1.00, ("linux_debugging",)),
        _competency("devops", "containers", "Containers", 0.95, ("container_scenario",)),
        _competency("devops", "cicd", "CI/CD", 0.95, ("pipeline_scenario",)),
        _competency("devops", "networking", "Networking", 0.85, ("network_debugging",)),
        _competency("devops", "cloud", "Cloud architecture", 0.90, ("cloud_design",)),
        _competency("devops", "reliability", "Reliability", 0.85, ("incident_response",)),
        _competency("devops", "observability", "Observability", 0.75, ("observability_scenario",)),
        _competency("devops", "automation", "Infrastructure automation", 0.70, ("iac_scenario",)),
    ),
)

ACTIVE_ROLES = (BACKEND, ML, DEVOPS)


def get_active_roles() -> tuple[RoleDefinition, ...]:
    return ACTIVE_ROLES


def get_role(role_id: str) -> RoleDefinition | None:
    return next((role for role in ACTIVE_ROLES if role.id == role_id and role.active), None)
