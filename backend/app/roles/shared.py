"""Reviewed conceptual crosswalk. IDs link meanings, never candidate mastery."""

SHARED_VERSION = "shared-concepts.v1"
SHARED_CONCEPTS: dict[str, tuple[str, ...]] = {
    "delivery.containers": ("backend.deployment.containers", "devops.containers.images"),
    "delivery.releases": (
        "backend.deployment.rollouts",
        "devops.cicd.rollbacks",
        "ml.production.releases",
    ),
    "reliability.diagnosis": ("backend.reliability.incidents", "devops.observability.diagnosis"),
    "reliability.recovery": ("backend.reliability.recovery", "devops.reliability.resilience"),
    "security.secrets": ("backend.deployment.secrets", "devops.automation.secrets"),
}


def concepts_for(topic_id: str) -> tuple[str, ...]:
    return tuple(key for key, topics in SHARED_CONCEPTS.items() if topic_id in topics)
