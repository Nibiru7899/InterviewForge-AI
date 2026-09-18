from datetime import datetime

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


class ConsentResponse(ConsentRequest):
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
    resume_id: str
    policy: str = "optimized_adaptive"
    mode: str = "adaptive_role"
    project_id: str | None = None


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


class CompetencyReportResponse(BaseModel):
    competency_id: str
    name: str
    status: str
    mastery: float
    target_mastery: float | None = None
    confidence: float
    reliable_gap: float | None = None
    evidence_count: int
    independent_evidence_count: int
    contradiction_count: int
    evidence_summary: list[str]
    misconceptions: list[str]
    next_practice: str


class ReportResponse(BaseModel):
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
    competencies: list[CompetencyReportResponse]
    narrative: str


class ProgressResponse(BaseModel):
    role_id: str
    competency_id: str
    status: str
    mastery_summary: float
    evidence_sessions: int
    updated_at: datetime


class DeleteAccountRequest(BaseModel):
    password: str = Field(min_length=12, max_length=128)
