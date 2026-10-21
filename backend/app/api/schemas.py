from datetime import datetime
from typing import Literal

from pydantic import BaseModel, EmailStr, Field


class RegisterRequest(BaseModel):
    email: EmailStr
    password: str = Field(min_length=12, max_length=128)


class LoginRequest(RegisterRequest):
    pass


class AuthResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"


class UserResponse(BaseModel):
    id: str
    email: EmailStr


class ConsentRequest(BaseModel):
    hosted_processing: bool = False
    long_term_memory: bool = False
    expected_revision: int | None = Field(default=None, ge=1)


class ConsentResponse(BaseModel):
    hosted_processing: bool
    long_term_memory: bool
    revision: int
    updated_at: datetime


class ResumeResponse(BaseModel):
    id: str
    original_filename: str
    redacted_text: str
    is_confirmed: bool


class ResumeConfirmationRequest(BaseModel):
    corrected_redacted_text: str = Field(min_length=1, max_length=100_000)


class ResumeConfirmationResponse(BaseModel):
    resume_id: str
    version_id: str
    confirmed_at: datetime


class ProjectUpdateRequest(BaseModel):
    name: str = Field(min_length=1, max_length=120)
    description: str = Field(default="", max_length=4000)
    technologies: list[str] = Field(default_factory=list, max_length=30)
    contribution: str = Field(default="", max_length=4000)
    architecture: str = Field(default="", max_length=4000)
    outcomes: list[str] = Field(default_factory=list, max_length=20)
    metrics: list[str] = Field(default_factory=list, max_length=20)
    uncertainties: list[str] = Field(default_factory=list, max_length=20)
    duration: str = Field(default="", max_length=200)
    claimed_contributions: list[str] = Field(default_factory=list, max_length=20)
    architecture_components: list[str] = Field(default_factory=list, max_length=20)
    methods_models: list[str] = Field(default_factory=list, max_length=20)
    evaluation_metrics: list[str] = Field(default_factory=list, max_length=20)
    datasets: list[str] = Field(default_factory=list, max_length=20)
    deployment_details: list[str] = Field(default_factory=list, max_length=20)
    results_outcomes: list[str] = Field(default_factory=list, max_length=20)
    links: list[str] = Field(default_factory=list, max_length=20)
    source_type: str = "RESUME_EXTRACTED"


class ProjectResponse(ProjectUpdateRequest):
    id: str
    source_span_ids: list[str]
    is_confirmed: bool
    extraction_source: str = "deterministic"


class CompetencyResponse(BaseModel):
    id: str
    name: str
    definition: str
    importance: float
    version: str


class RoleResponse(BaseModel):
    id: str
    name: str
    version: str
    competencies: list[CompetencyResponse]


class CreateSessionRequest(BaseModel):
    role_id: str | None = None
    resume_id: str | None = None
    policy: str = "optimized_adaptive"
    mode: str = "adaptive_role"
    project_id: str | None = None
    job_description: str | None = Field(default=None, max_length=20_000)
    job_target_digest: str | None = Field(default=None, min_length=64, max_length=64)


class JobTargetRequest(BaseModel):
    role_id: str
    text: str = Field(min_length=1, max_length=20_000)


class TranscriptionResponse(BaseModel):
    text: str
    processing_ms: int
    audio_seconds: float
    real_time_factor: float | None
    operation_id: str | None = None
    request_id: str | None = None
    status: str = "ready"
    expires_at: str | None = None


class SessionResponse(BaseModel):
    id: str
    role_id: str | None
    role_name: str | None
    role_version: str | None
    display_title: str
    status: str
    mode: str
    project_name: str | None
    parent_session_id: str | None = None
    target_competency_names: list[str] = Field(default_factory=list)
    competency_count: int
    created_at: datetime


class AnswerRequest(BaseModel):
    answer: str = Field(min_length=1, max_length=20_000)
    idempotency_key: str = Field(min_length=8, max_length=128)


class OperationRequest(BaseModel):
    kind: Literal["start", "answer", "finish"]
    idempotency_key: str = Field(min_length=8, max_length=128)
    answer: str | None = Field(default=None, min_length=1, max_length=20_000)


class OperationResponse(BaseModel):
    id: str
    session_id: str
    kind: str
    status: str
    retryable: bool
    message: str | None
    request_key: str
    phase: str | None = None
    processing_age_seconds: int | None = None


class LiveTurnResponse(BaseModel):
    id: str
    sequence: int
    category: str
    question: str


class LiveSessionResponse(BaseModel):
    session_id: str
    role_name: str | None
    display_title: str
    status: str
    mode: str
    project_name: str | None
    generation_state: str
    generation_message: str | None = None
    question_number: int
    question_budget: int
    elapsed_seconds: int
    time_budget_seconds: int
    can_resume: bool
    stopping_reason: str | None
    turn: LiveTurnResponse | None


class ClarificationRequest(BaseModel):
    request: str = Field(min_length=1, max_length=1000)


class ClarificationResponse(BaseModel):
    clarification: str


class RevisionAttemptResponse(BaseModel):
    id: str
    answer: str
    created_at: datetime


class RevisionQuestionResponse(BaseModel):
    turn_id: str
    session_id: str
    display_title: str
    role_id: str | None
    project_id: str | None
    topic: str
    question: str
    answer: str | None
    asked_at: datetime
    bookmarked: bool
    evaluation_status: str
    feedback: list[str]
    attempts: list[RevisionAttemptResponse]
    can_practice: bool


class RevisionBookmarkRequest(BaseModel):
    bookmarked: bool


class RevisionAttemptRequest(BaseModel):
    answer: str = Field(min_length=1, max_length=20_000)
    idempotency_key: str = Field(min_length=8, max_length=128)


class CompetencyReportResponse(BaseModel):
    competency_id: str
    name: str
    status: str
    presentation_status: str | None = None
    evaluation_state: str | None = None
    answered_count: int = 0
    uncertainty: float | None = None
    highest_demonstrated_difficulty: float | None = None
    missing_concepts: list[str] = Field(default_factory=list)
    mastery: float
    target_mastery: float | None = None
    confidence: float
    observed_score: float | None = None
    evidence_score: float | None = None
    score_confidence: float = 0.0
    reliable_gap: float | None = None
    evidence_count: int
    independent_evidence_count: int
    contradiction_count: int
    evidence_summary: list[str]
    misconceptions: list[str]
    assessment_basis: str
    next_practice: str


class FinalScoringResponse(BaseModel):
    version: str
    label: str
    overall_score: int | None = None
    coverage_percent: int
    confidence_percent: int
    assessed_area_count: int
    total_area_count: int
    is_provisional: bool
    basis: str


class ReportResponse(BaseModel):
    contradiction_history: list[dict[str, object]] = Field(default_factory=list)
    assessment_measurement: dict[str, object] = Field(default_factory=dict)
    report_version: str = "historical"
    session_id: str
    role_id: str | None
    role_name: str | None
    display_title: str
    mode: str
    project: dict[str, object] | None
    skill_gaps: list[dict[str, object]]
    coverage_limitations: list[dict[str, str]]
    practice_roadmap: list[dict[str, object]]
    stopping_reason: str | None
    scoring: FinalScoringResponse
    competencies: list[CompetencyReportResponse]
    narrative: str
    question_audit: list[dict[str, object]] = Field(default_factory=list)
    resume_claims: list[dict[str, object]] = Field(default_factory=list)
    job_targeting: dict[str, object] = Field(default_factory=dict)


class ProgressResponse(BaseModel):
    role_id: str
    competency_id: str
    competency_name: str | None = None
    status: str
    mastery_summary: float
    evidence_sessions: int
    updated_at: datetime


class DeleteAccountRequest(BaseModel):
    password: str = Field(min_length=12, max_length=128)
