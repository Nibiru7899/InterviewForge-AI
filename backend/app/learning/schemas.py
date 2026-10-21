from typing import Literal

from pydantic import BaseModel, Field


class PlanRequest(BaseModel):
    role_id: str
    assessment_id: str | None = None
    target_session_id: str | None = None
    weekly_minutes: int = Field(default=180, ge=15, le=2400)
    idempotency_key: str = Field(min_length=1, max_length=128)


class Knowledge(BaseModel):
    topic_id: str
    state: Literal[
        "demonstrated",
        "supported_weakness",
        "insufficient_evidence",
        "not_assessed",
        "contradictory",
        "evaluation_unavailable",
    ]
    source_status: str
    evidence_ids: list[str] = Field(default_factory=list)
    turn_ids: list[str] = Field(default_factory=list)
    limitations: list[str] = Field(default_factory=list)


class LearningAction(BaseModel):
    id: str
    topic_id: str
    kind: Literal[
        "diagnostic", "foundation", "remediation", "exercise", "advanced", "planned_reassessment"
    ]
    title: str
    instructions: str
    minutes: int
    depends_on: list[str] = Field(default_factory=list)
    reason: str
    evidence_ids: list[str] = Field(default_factory=list)
    resource_id: str | None = None
    resource_url: str | None = None
    resource_title: str | None = None
    signup_required: bool = False


class UnmetPriority(BaseModel):
    topic_id: str
    reason: str
    prerequisite_path: list[str] = Field(default_factory=list)


class PlanContent(BaseModel):
    role_id: str
    weekly_minutes: int
    estimated_minutes: int
    policy_version: str
    catalog_version: str
    knowledge: list[Knowledge]
    actions: list[LearningAction]
    unmet: list[UnmetPriority]
    limitations: list[str]


class PlanResponse(PlanContent):
    id: str
    created_at: str
    input_fingerprint: str
    assessment_id: str | None
    target_session_id: str | None
    target_description: str


class CatalogCoverage(BaseModel):
    role_id: str
    covered_topics: int
    total_topics: int
    missing_topic_ids: list[str]


class CatalogResponse(BaseModel):
    version: str
    policy_version: str
    content_hash: str
    coverage: list[CatalogCoverage]


class LearningTarget(BaseModel):
    session_id: str
    role_id: str
    label: str
