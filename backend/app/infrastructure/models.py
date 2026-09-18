from datetime import UTC, datetime
from uuid import uuid4

from sqlalchemy import (
    JSON,
    Boolean,
    DateTime,
    Float,
    ForeignKey,
    Integer,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.infrastructure.database import Base


def new_id() -> str:
    return str(uuid4())


def now() -> datetime:
    return datetime.now(UTC)


class User(Base):
    __tablename__ = "users"
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    email: Mapped[str] = mapped_column(String(320), unique=True, index=True)
    password_hash: Mapped[str] = mapped_column(String(512))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now)
    resumes: Mapped[list["Resume"]] = relationship(back_populates="user")


class Consent(Base):
    __tablename__ = "consents"
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    user_id: Mapped[str] = mapped_column(ForeignKey("users.id"), index=True)
    hosted_processing: Mapped[bool] = mapped_column(Boolean, default=False)
    long_term_memory: Mapped[bool] = mapped_column(Boolean, default=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now, onupdate=now)


class Resume(Base):
    __tablename__ = "resumes"
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    user_id: Mapped[str] = mapped_column(ForeignKey("users.id"), index=True)
    original_filename: Mapped[str] = mapped_column(String(255))
    mime_type: Mapped[str] = mapped_column(String(128))
    encrypted_redacted_text: Mapped[str] = mapped_column(Text)
    confirmed_version_id: Mapped[str | None] = mapped_column(String(36), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now)
    user: Mapped[User] = relationship(back_populates="resumes")
    versions: Mapped[list["ResumeVersion"]] = relationship(back_populates="resume")


class ResumeVersion(Base):
    __tablename__ = "resume_versions"
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    resume_id: Mapped[str] = mapped_column(ForeignKey("resumes.id"), index=True)
    encrypted_redacted_text: Mapped[str] = mapped_column(Text)
    source_hash: Mapped[str] = mapped_column(String(64))
    confirmed_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now)
    resume: Mapped[Resume] = relationship(back_populates="versions")


class ResumeSpan(Base):
    __tablename__ = "resume_spans"
    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    resume_version_id: Mapped[str] = mapped_column(ForeignKey("resume_versions.id"), index=True)
    start_offset: Mapped[int] = mapped_column(Integer)
    end_offset: Mapped[int] = mapped_column(Integer)


class ResumeProject(Base):
    __tablename__ = "resume_projects"
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    resume_version_id: Mapped[str] = mapped_column(ForeignKey("resume_versions.id"), index=True)
    encrypted_payload: Mapped[str] = mapped_column(Text)
    source_span_ids: Mapped[list[str]] = mapped_column(JSON, default=list)
    is_confirmed: Mapped[bool] = mapped_column(Boolean, default=False)
    confirmed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    extraction_source: Mapped[str] = mapped_column(String(32), default="deterministic")
    extraction_validation: Mapped[dict[str, object]] = mapped_column(JSON, default=dict)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now)


class AssessmentSession(Base):
    __tablename__ = "assessment_sessions"
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    user_id: Mapped[str] = mapped_column(ForeignKey("users.id"), index=True)
    resume_version_id: Mapped[str] = mapped_column(ForeignKey("resume_versions.id"))
    role_id: Mapped[str | None] = mapped_column(String(128), index=True, nullable=True)
    role_version: Mapped[str | None] = mapped_column(String(32), nullable=True)
    policy: Mapped[str] = mapped_column(String(32), default="optimized_adaptive")
    mode: Mapped[str] = mapped_column(String(32), default="adaptive_role")
    selected_project_id: Mapped[str | None] = mapped_column(
        ForeignKey("resume_projects.id"), nullable=True
    )
    parent_session_id: Mapped[str | None] = mapped_column(String(36), nullable=True)
    target_competency_ids: Mapped[list[str]] = mapped_column(JSON, default=list)
    status: Mapped[str] = mapped_column(String(32), default="ready")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now)
    started_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    active_started_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    active_seconds: Mapped[int] = mapped_column(Integer, default=0)
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    question_budget: Mapped[int] = mapped_column(Integer, default=12)
    time_budget_seconds: Mapped[int] = mapped_column(Integer, default=2700)
    stopping_reason: Mapped[str | None] = mapped_column(String(64), nullable=True)
    skill_states: Mapped[list["SessionCompetencyState"]] = relationship(back_populates="session")


class SessionCompetencyState(Base):
    __tablename__ = "session_competency_states"
    __table_args__ = (UniqueConstraint("session_id", "competency_id"),)
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    session_id: Mapped[str] = mapped_column(ForeignKey("assessment_sessions.id"), index=True)
    competency_id: Mapped[str] = mapped_column(String(128))
    competency_version: Mapped[str] = mapped_column(String(32))
    role_importance: Mapped[float] = mapped_column(Float)
    mastery: Mapped[float] = mapped_column(Float, default=0.5)
    uncertainty: Mapped[float] = mapped_column(Float, default=1.0)
    evidence_count: Mapped[int] = mapped_column(Integer, default=0)
    independent_evidence_count: Mapped[int] = mapped_column(Integer, default=0)
    contradiction_count: Mapped[int] = mapped_column(Integer, default=0)
    completed: Mapped[bool] = mapped_column(Boolean, default=False)
    coverage_status: Mapped[str] = mapped_column(String(32), default="not_assessed")
    highest_difficulty: Mapped[float] = mapped_column(Float, default=0.0)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now, onupdate=now)
    session: Mapped[AssessmentSession] = relationship(back_populates="skill_states")


class CandidateProfile(Base):
    __tablename__ = "candidate_profiles"
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    session_id: Mapped[str] = mapped_column(ForeignKey("assessment_sessions.id"), unique=True)
    encrypted_payload: Mapped[str] = mapped_column(Text)
    source: Mapped[str] = mapped_column(String(32))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now)


class InterviewBlueprint(Base):
    __tablename__ = "interview_blueprints"
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    session_id: Mapped[str] = mapped_column(ForeignKey("assessment_sessions.id"), unique=True)
    encrypted_payload: Mapped[str] = mapped_column(Text)
    source: Mapped[str] = mapped_column(String(32))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now)


class InterviewTurn(Base):
    __tablename__ = "interview_turns"
    __table_args__ = (UniqueConstraint("session_id", "sequence"),)
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    session_id: Mapped[str] = mapped_column(ForeignKey("assessment_sessions.id"), index=True)
    sequence: Mapped[int] = mapped_column(Integer)
    question_id: Mapped[str] = mapped_column(String(160))
    question_version: Mapped[str] = mapped_column(String(32))
    primary_competency_id: Mapped[str] = mapped_column(String(128))
    question_source: Mapped[str] = mapped_column(String(32), default="catalog")
    question_intent: Mapped[str] = mapped_column(String(32), default="switch_competency")
    difficulty: Mapped[float] = mapped_column(Float, default=0.5)
    parent_turn_id: Mapped[str | None] = mapped_column(String(36), nullable=True)
    prompt_hash: Mapped[str | None] = mapped_column(String(64), nullable=True)
    generation_validation: Mapped[dict[str, object]] = mapped_column(JSON, default=dict)
    fallback_reason: Mapped[str | None] = mapped_column(String(64), nullable=True)
    follow_up_signals: Mapped[dict[str, object]] = mapped_column(JSON, default=dict)
    encrypted_question: Mapped[str] = mapped_column(Text)
    encrypted_answer: Mapped[str | None] = mapped_column(Text, nullable=True)
    idempotency_key: Mapped[str | None] = mapped_column(String(128), nullable=True)
    status: Mapped[str] = mapped_column(String(32), default="asked")
    asked_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now)
    answered_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


class QuestionSelectionDecision(Base):
    __tablename__ = "question_selection_decisions"
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    session_id: Mapped[str] = mapped_column(ForeignKey("assessment_sessions.id"), index=True)
    turn_sequence: Mapped[int] = mapped_column(Integer)
    selected_question_id: Mapped[str | None] = mapped_column(String(160), nullable=True)
    utility_score: Mapped[float | None] = mapped_column(Float, nullable=True)
    breakdown: Mapped[dict[str, float]] = mapped_column(JSON, default=dict)
    exclusions: Mapped[dict[str, str]] = mapped_column(JSON, default=dict)
    stopping_reason: Mapped[str | None] = mapped_column(String(64), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now)


class CompetencyEvidence(Base):
    __tablename__ = "competency_evidence"
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    session_id: Mapped[str] = mapped_column(ForeignKey("assessment_sessions.id"), index=True)
    turn_id: Mapped[str] = mapped_column(ForeignKey("interview_turns.id"), index=True)
    competency_id: Mapped[str] = mapped_column(String(128))
    criterion_id: Mapped[str] = mapped_column(String(128), default="aggregate")
    novelty_family: Mapped[str] = mapped_column(String(128))
    score: Mapped[float] = mapped_column(Float)
    reliability: Mapped[float] = mapped_column(Float)
    start_offset: Mapped[int] = mapped_column(Integer)
    end_offset: Mapped[int] = mapped_column(Integer)
    encrypted_quote: Mapped[str] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now)


class AgentCall(Base):
    __tablename__ = "agent_calls"
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    session_id: Mapped[str | None] = mapped_column(
        ForeignKey("assessment_sessions.id"), index=True, nullable=True
    )
    resume_version_id: Mapped[str | None] = mapped_column(
        ForeignKey("resume_versions.id"), index=True, nullable=True
    )
    agent_role: Mapped[str] = mapped_column(String(32))
    model_id: Mapped[str] = mapped_column(String(255))
    outcome: Mapped[str] = mapped_column(String(32))
    failure_code: Mapped[str | None] = mapped_column(String(64), nullable=True)
    latency_ms: Mapped[int | None] = mapped_column(Integer, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now)


class PlannerAction(Base):
    __tablename__ = "planner_actions"
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    session_id: Mapped[str] = mapped_column(ForeignKey("assessment_sessions.id"), index=True)
    after_turn_id: Mapped[str] = mapped_column(ForeignKey("interview_turns.id"), unique=True)
    proposed_action: Mapped[str] = mapped_column(String(32))
    approved_action: Mapped[str] = mapped_column(String(32))
    target_competency_id: Mapped[str] = mapped_column(String(128))
    target_difficulty: Mapped[float] = mapped_column(Float)
    reason_codes: Mapped[list[str]] = mapped_column(JSON, default=list)
    source: Mapped[str] = mapped_column(String(32))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now)


class ClarificationEvent(Base):
    __tablename__ = "clarification_events"
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    session_id: Mapped[str] = mapped_column(ForeignKey("assessment_sessions.id"), index=True)
    turn_id: Mapped[str] = mapped_column(ForeignKey("interview_turns.id"), unique=True)
    encrypted_request: Mapped[str] = mapped_column(Text)
    encrypted_response: Mapped[str] = mapped_column(Text)
    source: Mapped[str] = mapped_column(String(32))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now)


class AssessmentReport(Base):
    __tablename__ = "assessment_reports"
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    session_id: Mapped[str] = mapped_column(ForeignKey("assessment_sessions.id"), unique=True)
    facts: Mapped[dict[str, object]] = mapped_column(JSON)
    encrypted_narrative: Mapped[str] = mapped_column(Text)
    narrative_source: Mapped[str] = mapped_column(String(32))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now)


class SkillMemory(Base):
    __tablename__ = "skill_memories"
    __table_args__ = (UniqueConstraint("user_id", "role_id", "competency_id"),)
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    user_id: Mapped[str] = mapped_column(ForeignKey("users.id"), index=True)
    role_id: Mapped[str] = mapped_column(String(128))
    competency_id: Mapped[str] = mapped_column(String(128))
    status: Mapped[str] = mapped_column(String(32))
    mastery_summary: Mapped[float] = mapped_column(Float)
    evidence_sessions: Mapped[int] = mapped_column(Integer, default=1)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now, onupdate=now)
