"""Read-only labels for the learning coach: humanized topics and prerequisite edges."""

from pydantic import BaseModel

from app.learning.catalog import EDGES, nodes
from app.roles.catalog import get_active_roles


class CoachTopic(BaseModel):
    id: str
    name: str
    role_id: str
    competency_id: str
    competency_name: str
    importance: float
    prerequisites: list[str]


class CoachResponse(BaseModel):
    role_id: str | None
    topics: list[CoachTopic]


def coach_topics(role_id: str | None = None) -> CoachResponse:
    """Static catalog labels only; no candidate evidence, rubric or mastery data."""
    competencies = {c.id: c.name for role in get_active_roles() for c in role.competencies}
    prerequisites: dict[str, list[str]] = {}
    for edge in EDGES:
        prerequisites.setdefault(edge.dependent, []).append(edge.prerequisite)
    topics = [
        CoachTopic(
            id=topic_id,
            name=str(node["name"]),
            role_id=str(node["role_id"]),
            competency_id=str(node["competency_id"]),
            competency_name=competencies.get(
                str(node["competency_id"]), str(node["competency_id"])
            ),
            importance=float(node["importance"]),
            prerequisites=sorted(prerequisites.get(topic_id, [])),
        )
        for topic_id, node in nodes().items()
        if role_id is None or node["role_id"] == role_id
    ]
    return CoachResponse(role_id=role_id, topics=topics)
