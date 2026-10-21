from typing import Literal

from pydantic import BaseModel, Field

from app.learning.schemas import LearningAction, PlanResponse

type LearningAssessmentPurpose = Literal["learning_diagnostic", "learning_reassessment"]


class ActivateRequest(BaseModel):
    idempotency_key: str = Field(min_length=8, max_length=128)
    new_week: bool = False


class ActivityRequest(BaseModel):
    kind: Literal[
        "resource_opened",
        "began",
        "completed",
        "exercise_attempted",
        "reflection",
        "skipped",
        "time_correction",
    ]
    idempotency_key: str = Field(min_length=8, max_length=128)
    expected_revision: int = Field(ge=0)
    minutes: int | None = Field(default=None, ge=0, le=2400)
    notes: str = Field(default="", max_length=10000)


class AssessmentTaskRequest(BaseModel):
    idempotency_key: str = Field(min_length=8, max_length=128)
    expected_revision: int = Field(ge=0)


class AttachRequest(BaseModel):
    session_id: str
    idempotency_key: str = Field(min_length=8, max_length=128)


class TaskView(BaseModel):
    id: str
    action: LearningAction
    state: str
    revision: int
    spent_minutes: int
    reserved_minutes: int
    session_id: str | None
    session_status: str | None
    assessment_outcome: str | None
    eligible: bool
    blocked_reason: str | None
    source_session_ids: list[str] = Field(default_factory=list)


class JourneyView(BaseModel):
    id: str
    root_plan_id: str
    plan_history: list[str]
    cycle_id: str
    active: bool
    plan: PlanResponse
    weekly_minutes: int
    spent_minutes: int
    reserved_minutes: int
    remaining_minutes: int
    overrun_minutes: int
    tasks: list[TaskView]
    changes: dict[str, object]
    pending_replans: int


class ActivityView(BaseModel):
    id: str
    task_id: str | None
    plan_id: str
    kind: str
    minutes_delta: int
    notes: str
    reference_id: str | None
    created_at: str


class LearningOrigin(BaseModel):
    journey_id: str
    task_id: str
    plan_id: str
    purpose: LearningAssessmentPurpose
