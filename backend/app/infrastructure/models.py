import json
from datetime import UTC, datetime
from uuid import uuid4

from sqlalchemy import (
    JSON,
    BigInteger,
    Boolean,
    CheckConstraint,
    DateTime,
    Float,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    UniqueConstraint,
    select,
)
from sqlalchemy.orm import Mapped, mapped_column, object_session, relationship

from app.infrastructure.crypto import decrypt_bound, encrypt_bound
from app.infrastructure.database import Base


def new_id() -> str:
    return str(uuid4())


def now() -> datetime:
    return datetime.now(UTC)


class User(Base):
    __tablename__ = "users"
    __table_args__ = (UniqueConstraint("email"),)
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    email: Mapped[str] = mapped_column(String(320), index=True)
    password_hash: Mapped[str] = mapped_column(String(512))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now)
    resumes: Mapped[list["Resume"]] = relationship(back_populates="user")


class Consent(Base):
    __tablename__ = "consents"
    __table_args__ = (UniqueConstraint("user_id", name="uq_consents_user_id"),)
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    user_id: Mapped[str] = mapped_column(ForeignKey("users.id"), index=True)
    hosted_processing: Mapped[bool] = mapped_column(Boolean, default=False)
    long_term_memory: Mapped[bool] = mapped_column(Boolean, default=False)
    revision: Mapped[int] = mapped_column(Integer, default=1, server_default="1")
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now, onupdate=now)


class Resume(Base):
    __tablename__ = "resumes"
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    user_id: Mapped[str] = mapped_column(ForeignKey("users.id"), index=True)
    original_filename: Mapped[str] = mapped_column(String(255))
    mime_type: Mapped[str] = mapped_column(String(128))
    encrypted_redacted_text: Mapped[str] = mapped_column(Text)
    encrypted_extraction: Mapped[str | None] = mapped_column(Text, nullable=True)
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
    encrypted_structure: Mapped[str | None] = mapped_column(Text, nullable=True)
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
    resume_version_id: Mapped[str | None] = mapped_column(
        ForeignKey("resume_versions.id"), nullable=True
    )
    role_id: Mapped[str | None] = mapped_column(String(128), index=True, nullable=True)
    role_version: Mapped[str | None] = mapped_column(String(32), nullable=True)
    policy: Mapped[str] = mapped_column(String(32), default="optimized_adaptive")
    mode: Mapped[str] = mapped_column(String(32), default="adaptive_role")
    selected_project_id: Mapped[str | None] = mapped_column(
        ForeignKey("resume_projects.id"), nullable=True
    )
    encrypted_project_snapshot: Mapped[str | None] = mapped_column(Text, nullable=True)
    parent_session_id: Mapped[str | None] = mapped_column(String(36), nullable=True)
    target_competency_ids: Mapped[list[str]] = mapped_column(JSON, default=list)
    encrypted_job_description: Mapped[str | None] = mapped_column(Text, nullable=True)
    job_targeting: Mapped[dict[str, object]] = mapped_column(JSON, default=dict)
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

    def _learning_metadata(self) -> dict[str, str]:
        cached = getattr(self, "_learning_metadata_cache", None)
        if isinstance(cached, dict):
            return {str(k): str(v) for k, v in cached.items()}
        db = object_session(self)
        if db is None:
            return {}
        attempt = db.scalar(select(LearningAttempt).where(LearningAttempt.session_id == self.id))
        metadata = {}
        if attempt is not None:
            context = json.loads(
                decrypt_bound(
                    attempt.encrypted_context, f"learning-attempt:{self.user_id}:{attempt.id}"
                )
            )
            metadata = {"purpose": attempt.purpose, "topic_id": str(context["topic_id"])}
        setattr(self, "_learning_metadata_cache", metadata)
        return metadata

    @property
    def learning_purpose(self) -> str | None:
        return self._learning_metadata().get("purpose")

    @property
    def learning_topic_id(self) -> str | None:
        return self._learning_metadata().get("topic_id")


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
    familiarity: Mapped[dict[str, object]] = mapped_column(JSON, default=dict)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now, onupdate=now)
    session: Mapped[AssessmentSession] = relationship(back_populates="skill_states")


class ResumeProfileCache(Base):
    __tablename__ = "resume_profile_cache"
    resume_version_id: Mapped[str] = mapped_column(
        ForeignKey("resume_versions.id"), primary_key=True
    )
    encrypted_payload: Mapped[str] = mapped_column(Text)
    source: Mapped[str] = mapped_column(String(32))
    model_id: Mapped[str] = mapped_column(String(255))
    contract_version: Mapped[str] = mapped_column(String(32), default="profile-v2")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now)


class InterviewOperation(Base):
    __tablename__ = "interview_operations"
    __table_args__ = (
        UniqueConstraint("session_id", "idempotency_key", name="uq_operation_submission"),
        UniqueConstraint("session_id", "active_slot", name="uq_session_active_operation"),
    )
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    session_id: Mapped[str] = mapped_column(ForeignKey("assessment_sessions.id"), index=True)
    turn_id: Mapped[str | None] = mapped_column(ForeignKey("interview_turns.id"), nullable=True)
    kind: Mapped[str] = mapped_column(String(16))
    idempotency_key: Mapped[str] = mapped_column(String(128))
    request_hash: Mapped[str] = mapped_column(String(64))
    status: Mapped[str] = mapped_column(String(16), default="preparing")
    active_slot: Mapped[int | None] = mapped_column(Integer, nullable=True, default=1)
    failure_code: Mapped[str | None] = mapped_column(String(32), nullable=True)
    latency_ms: Mapped[int | None] = mapped_column(Integer, nullable=True)
    execution_ms: Mapped[int | None] = mapped_column(Integer, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now)
    queued_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    lease_owner: Mapped[str | None] = mapped_column(String(36), nullable=True)
    lease_expires_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )


class CandidateTopicAnchor(Base):
    __tablename__ = "candidate_topic_anchors"
    __table_args__ = (UniqueConstraint("turn_id", "topic_id", name="uq_anchor_turn_topic"),)
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    session_id: Mapped[str] = mapped_column(ForeignKey("assessment_sessions.id"), index=True)
    turn_id: Mapped[str] = mapped_column(ForeignKey("interview_turns.id"), index=True)
    answer_version: Mapped[str] = mapped_column(String(64))
    topic_id: Mapped[str] = mapped_column(String(160))
    competency_id: Mapped[str] = mapped_column(String(128))
    start_offset: Mapped[int] = mapped_column(Integer)
    end_offset: Mapped[int] = mapped_column(Integer)
    encrypted_quote: Mapped[str] = mapped_column(Text)
    stance: Mapped[str] = mapped_column(String(24))
    evidence_kind: Mapped[str] = mapped_column(String(32))
    relevance: Mapped[str] = mapped_column(String(16))
    probe_eligible: Mapped[bool] = mapped_column(Boolean, default=False)
    version: Mapped[str] = mapped_column(String(32), default="anchors.v1")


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
    __table_args__ = (
        UniqueConstraint("session_id", "sequence"),
        Index(
            "uq_interview_turn_session_idempotency", "session_id", "idempotency_key", unique=True
        ),
    )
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
    _legacy_follow_up_signals: Mapped[dict[str, object]] = mapped_column(
        "follow_up_signals", JSON, default=dict
    )
    encrypted_follow_up_signals: Mapped[str | None] = mapped_column(Text, nullable=True)
    encrypted_question: Mapped[str] = mapped_column(Text)
    encrypted_answer: Mapped[str | None] = mapped_column(Text, nullable=True)
    idempotency_key: Mapped[str | None] = mapped_column(String(128), nullable=True)
    status: Mapped[str] = mapped_column(String(32), default="asked")
    asked_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now)
    answered_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    reference_question_id: Mapped[str | None] = mapped_column(String(160), nullable=True)
    assessment_objective: Mapped[dict[str, object]] = mapped_column(JSON, default=dict)
    rubric_snapshot: Mapped[dict[str, object]] = mapped_column(JSON, default=dict)
    question_signature: Mapped[str | None] = mapped_column(String(64), nullable=True)

    @property
    def follow_up_signals(self) -> dict[str, object]:
        if self.encrypted_follow_up_signals:
            value = json.loads(
                decrypt_bound(
                    self.encrypted_follow_up_signals,
                    context=f"turn:{self.id}:{self.session_id}:signals",
                )
            )
            if not isinstance(value, dict):
                raise ValueError("Invalid encrypted signals")
            return value
        return self._legacy_follow_up_signals or {}

    @follow_up_signals.setter
    def follow_up_signals(self, value: dict[str, object]) -> None:
        if not self.session_id:
            raise ValueError("Signal encryption requires a session context")
        if self.id is None:
            self.id = new_id()
        self.encrypted_follow_up_signals = encrypt_bound(
            json.dumps(value), context=f"turn:{self.id}:{self.session_id}:signals"
        )
        self._legacy_follow_up_signals = {}


class RevisionBookmark(Base):
    __tablename__ = "revision_bookmarks"
    turn_id: Mapped[str] = mapped_column(ForeignKey("interview_turns.id"), primary_key=True)
    user_id: Mapped[str] = mapped_column(ForeignKey("users.id"), index=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now)


class RevisionAttempt(Base):
    __tablename__ = "revision_attempts"
    __table_args__ = (UniqueConstraint("turn_id", "idempotency_key"),)
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    turn_id: Mapped[str] = mapped_column(ForeignKey("interview_turns.id"), index=True)
    user_id: Mapped[str] = mapped_column(ForeignKey("users.id"), index=True)
    encrypted_answer: Mapped[str] = mapped_column(Text)
    idempotency_key: Mapped[str] = mapped_column(String(128))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now)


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


class EvidenceContradiction(Base):
    __tablename__ = "evidence_contradictions"
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    session_id: Mapped[str] = mapped_column(ForeignKey("assessment_sessions.id"), index=True)
    competency_id: Mapped[str] = mapped_column(String(128))
    evidence_a_id: Mapped[str] = mapped_column(ForeignKey("competency_evidence.id"))
    evidence_b_id: Mapped[str] = mapped_column(ForeignKey("competency_evidence.id"), unique=True)
    encrypted_conflict_summary: Mapped[str] = mapped_column(Text)
    status: Mapped[str] = mapped_column(String(16), default="OPEN")
    resolution_evidence_id: Mapped[str | None] = mapped_column(
        ForeignKey("competency_evidence.id"), nullable=True
    )
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now)
    resolved_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


class AgentCall(Base):
    __tablename__ = "agent_calls"
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    operation_id: Mapped[str | None] = mapped_column(String(36), nullable=True, index=True)
    session_id: Mapped[str | None] = mapped_column(
        ForeignKey("assessment_sessions.id"), index=True, nullable=True
    )
    resume_version_id: Mapped[str | None] = mapped_column(
        ForeignKey("resume_versions.id"), index=True, nullable=True
    )
    agent_role: Mapped[str] = mapped_column(String(32))
    returned_model_id: Mapped[str | None] = mapped_column(String(255), nullable=True)
    model_id: Mapped[str] = mapped_column(String(255))
    outcome: Mapped[str] = mapped_column(String(32))
    http_status: Mapped[int | None] = mapped_column(Integer, nullable=True)
    schema_valid: Mapped[bool | None] = mapped_column(Boolean, nullable=True)
    application_accepted: Mapped[bool | None] = mapped_column(Boolean, nullable=True)
    fallback_used: Mapped[bool | None] = mapped_column(Boolean, nullable=True)
    failure_code: Mapped[str | None] = mapped_column(String(64), nullable=True)
    latency_ms: Mapped[int | None] = mapped_column(Integer, nullable=True)
    request_count: Mapped[int] = mapped_column(Integer, default=0)
    prompt_tokens: Mapped[int | None] = mapped_column(Integer, nullable=True)
    completion_tokens: Mapped[int | None] = mapped_column(Integer, nullable=True)
    prompt_version: Mapped[str | None] = mapped_column(String(64), nullable=True)
    prompt_characters: Mapped[int | None] = mapped_column(Integer, nullable=True)
    request_bytes: Mapped[int | None] = mapped_column(Integer, nullable=True)
    attempts: Mapped[list["AgentAttempt"]] = relationship(
        cascade="all, delete-orphan", passive_deletes=True, order_by="AgentAttempt.ordinal"
    )
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now)


class AgentAttempt(Base):
    __tablename__ = "agent_attempts"
    agent_call_id: Mapped[str] = mapped_column(
        ForeignKey("agent_calls.id", ondelete="CASCADE"), primary_key=True
    )
    ordinal: Mapped[int] = mapped_column(Integer, primary_key=True)
    request_bytes: Mapped[int] = mapped_column(Integer)
    prompt_characters: Mapped[int] = mapped_column(Integer)
    outcome: Mapped[str] = mapped_column(String(32))
    latency_ms: Mapped[int | None] = mapped_column(Integer, nullable=True)
    http_status: Mapped[int | None] = mapped_column(Integer, nullable=True)
    prompt_tokens: Mapped[int | None] = mapped_column(Integer, nullable=True)
    completion_tokens: Mapped[int | None] = mapped_column(Integer, nullable=True)
    returned_model_id: Mapped[str | None] = mapped_column(String(255), nullable=True)
    schema_valid: Mapped[bool | None] = mapped_column(Boolean, nullable=True)


class InferenceBudget(Base):
    __tablename__ = "inference_budgets"
    __table_args__ = (
        CheckConstraint(
            "requests >= 0 AND tokens >= 0 AND micro_usd >= 0", name="ck_inference_balance"
        ),
    )
    id: Mapped[str] = mapped_column(String(36), primary_key=True)
    policy_hash: Mapped[str] = mapped_column(String(64))
    frozen: Mapped[bool] = mapped_column(Boolean, default=False)
    requests: Mapped[int] = mapped_column(BigInteger, default=0)
    tokens: Mapped[int] = mapped_column(BigInteger, default=0)
    micro_usd: Mapped[int] = mapped_column(BigInteger, default=0)


class InferenceReservation(Base):
    __tablename__ = "inference_reservations"
    __table_args__ = (
        UniqueConstraint("budget_id", "attempt_key", name="uq_inference_attempt"),
        Index("ix_inference_owner_state", "budget_id", "user_id", "state"),
        CheckConstraint("tokens >= 0 AND micro_usd >= 0", name="ck_inference_reservation"),
        CheckConstraint(
            "state IN ('reserved','dispatched','settled','cancelled','unknown')",
            name="ck_inference_state",
        ),
    )
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    budget_id: Mapped[str] = mapped_column(ForeignKey("inference_budgets.id"))
    user_id: Mapped[str | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"))
    attempt_key: Mapped[str] = mapped_column(String(64))
    model_id: Mapped[str] = mapped_column(String(255))
    policy: Mapped[dict[str, int | bool]] = mapped_column(JSON)
    state: Mapped[str] = mapped_column(String(16), default="reserved")
    tokens: Mapped[int] = mapped_column(BigInteger)
    micro_usd: Mapped[int] = mapped_column(BigInteger)
    reason: Mapped[str | None] = mapped_column(String(64), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now)


class InferenceReceipt(Base):
    """Provider metadata only, independent of application leases and candidate content."""

    __tablename__ = "inference_receipts"
    reservation_id: Mapped[str] = mapped_column(
        ForeignKey("inference_reservations.id"), primary_key=True
    )
    dispatched_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now)
    finished_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    generation_id: Mapped[str | None] = mapped_column(String(255), nullable=True)
    request_id: Mapped[str | None] = mapped_column(String(255), nullable=True)
    http_status: Mapped[int | None] = mapped_column(Integer, nullable=True)
    inputs: Mapped[int | None] = mapped_column(BigInteger, nullable=True)
    outputs: Mapped[int | None] = mapped_column(BigInteger, nullable=True)
    reported_micro_usd: Mapped[int | None] = mapped_column(BigInteger, nullable=True)


class InferenceSlotRelease(Base):
    """Immutable maintenance audit; releasing a slot never settles its liability."""

    __tablename__ = "inference_slot_releases"
    reservation_id: Mapped[str] = mapped_column(
        ForeignKey("inference_reservations.id"), primary_key=True
    )
    policy_version: Mapped[str] = mapped_column(String(64))
    quarantine_seconds: Mapped[int] = mapped_column(Integer)
    operator_reference: Mapped[str] = mapped_column(String(128))
    offline_since: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    reason: Mapped[str] = mapped_column(String(64))
    retained_tokens: Mapped[int] = mapped_column(BigInteger)
    retained_micro_usd: Mapped[int] = mapped_column(BigInteger)
    released_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now)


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
    _legacy_facts: Mapped[dict[str, object]] = mapped_column("facts", JSON, default=dict)
    encrypted_facts: Mapped[str | None] = mapped_column(Text, nullable=True)
    encrypted_narrative: Mapped[str] = mapped_column(Text)
    narrative_source: Mapped[str] = mapped_column(String(32))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now)

    @property
    def facts(self) -> dict[str, object]:
        if self.encrypted_facts:
            value: dict[str, object] = json.loads(
                decrypt_bound(self.encrypted_facts, f"report:{self.id}:{self.session_id}:facts")
            )
            return value
        return self._legacy_facts or {}

    @facts.setter
    def facts(self, value: dict[str, object]) -> None:
        if self.id is None:
            self.id = new_id()
        self.encrypted_facts = encrypt_bound(
            json.dumps(value), f"report:{self.id}:{self.session_id}:facts"
        )
        self._legacy_facts = {}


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


class LearningCatalog(Base):
    __tablename__ = "learning_catalogs"
    version: Mapped[str] = mapped_column(String(64), primary_key=True)
    content_hash: Mapped[str] = mapped_column(String(64))
    snapshot: Mapped[dict[str, object]] = mapped_column(JSON)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now)


class LearningPlan(Base):
    __tablename__ = "learning_plans"
    __table_args__ = (
        UniqueConstraint("user_id", "input_fingerprint"),
        CheckConstraint("weekly_minutes BETWEEN 15 AND 2400", name="ck_learning_budget"),
    )
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    user_id: Mapped[str] = mapped_column(ForeignKey("users.id"), index=True)
    catalog_version: Mapped[str] = mapped_column(ForeignKey("learning_catalogs.version"))
    policy_version: Mapped[str] = mapped_column(String(64))
    input_fingerprint: Mapped[str] = mapped_column(String(64))
    assessment_id: Mapped[str | None] = mapped_column(
        ForeignKey("assessment_sessions.id"), nullable=True
    )
    target_session_id: Mapped[str | None] = mapped_column(
        ForeignKey("assessment_sessions.id"), nullable=True
    )
    weekly_minutes: Mapped[int] = mapped_column(Integer)
    encrypted_snapshot: Mapped[str] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now)


class LearningPlanRequest(Base):
    __tablename__ = "learning_plan_requests"
    user_id: Mapped[str] = mapped_column(ForeignKey("users.id"), primary_key=True)
    key: Mapped[str] = mapped_column(String(128), primary_key=True)
    request_hash: Mapped[str] = mapped_column(String(64))
    plan_id: Mapped[str] = mapped_column(ForeignKey("learning_plans.id"), index=True)


class LearningPlanAction(Base):
    __tablename__ = "learning_plan_actions"
    plan_id: Mapped[str] = mapped_column(ForeignKey("learning_plans.id"), primary_key=True)
    ordinal: Mapped[int] = mapped_column(Integer, primary_key=True)
    encrypted_payload: Mapped[str] = mapped_column(Text)


class LearningCycle(Base):
    __tablename__ = "learning_cycles"
    __table_args__ = (UniqueConstraint("user_id", "active_slot"),)
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    user_id: Mapped[str] = mapped_column(ForeignKey("users.id"), index=True)
    weekly_minutes: Mapped[int] = mapped_column(Integer)
    active_slot: Mapped[int | None] = mapped_column(Integer, nullable=True, default=1)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now)


class LearningJourney(Base):
    __tablename__ = "learning_journeys"
    __table_args__ = (
        UniqueConstraint("cycle_id", "root_plan_id"),
        UniqueConstraint("cycle_id", "active_slot"),
    )
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    user_id: Mapped[str] = mapped_column(ForeignKey("users.id"), index=True)
    cycle_id: Mapped[str] = mapped_column(ForeignKey("learning_cycles.id"), index=True)
    root_plan_id: Mapped[str] = mapped_column(ForeignKey("learning_plans.id"))
    current_plan_id: Mapped[str] = mapped_column(ForeignKey("learning_plans.id"))
    active_slot: Mapped[int | None] = mapped_column(Integer, nullable=True, default=1)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now)


class LearningTask(Base):
    __tablename__ = "learning_tasks"
    __table_args__ = (UniqueConstraint("journey_id", "action_key"),)
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    journey_id: Mapped[str] = mapped_column(ForeignKey("learning_journeys.id"), index=True)
    origin_plan_id: Mapped[str] = mapped_column(ForeignKey("learning_plans.id"))
    action_key: Mapped[str] = mapped_column(String(180))
    state: Mapped[str] = mapped_column(String(32), default="available")
    spent_minutes: Mapped[int] = mapped_column(Integer, default=0)
    reserved_minutes: Mapped[int] = mapped_column(Integer, default=0)
    revision: Mapped[int] = mapped_column(Integer, default=0)


class LearningActivity(Base):
    __tablename__ = "learning_activities"
    __table_args__ = (UniqueConstraint("user_id", "request_key"),)
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    user_id: Mapped[str] = mapped_column(ForeignKey("users.id"), index=True)
    task_id: Mapped[str | None] = mapped_column(ForeignKey("learning_tasks.id"), nullable=True)
    cycle_id: Mapped[str] = mapped_column(ForeignKey("learning_cycles.id"), index=True)
    plan_id: Mapped[str] = mapped_column(ForeignKey("learning_plans.id"))
    request_key: Mapped[str] = mapped_column(String(128))
    request_hash: Mapped[str] = mapped_column(String(64))
    kind: Mapped[str] = mapped_column(String(40))
    minutes_delta: Mapped[int] = mapped_column(Integer, default=0)
    encrypted_notes: Mapped[str] = mapped_column(Text)
    reference_id: Mapped[str | None] = mapped_column(String(36), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now)


class LearningAttempt(Base):
    __tablename__ = "learning_attempts"
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    task_id: Mapped[str] = mapped_column(ForeignKey("learning_tasks.id"), index=True)
    plan_id: Mapped[str] = mapped_column(ForeignKey("learning_plans.id"))
    session_id: Mapped[str] = mapped_column(ForeignKey("assessment_sessions.id"), unique=True)
    purpose: Mapped[str] = mapped_column(String(32))
    encrypted_context: Mapped[str] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now)


class LearningReplanEvent(Base):
    __tablename__ = "learning_replan_events"
    __table_args__ = (UniqueConstraint("journey_id", "fingerprint"),)
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    journey_id: Mapped[str] = mapped_column(ForeignKey("learning_journeys.id"), index=True)
    session_id: Mapped[str] = mapped_column(ForeignKey("assessment_sessions.id"))
    fingerprint: Mapped[str] = mapped_column(String(64))
    status: Mapped[str] = mapped_column(String(20), default="pending")
    result_plan_id: Mapped[str | None] = mapped_column(
        ForeignKey("learning_plans.id"), nullable=True
    )
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now)


class LearningPlanRevision(Base):
    __tablename__ = "learning_plan_revisions"
    plan_id: Mapped[str] = mapped_column(ForeignKey("learning_plans.id"), primary_key=True)
    journey_id: Mapped[str] = mapped_column(ForeignKey("learning_journeys.id"), index=True)
    previous_plan_id: Mapped[str | None] = mapped_column(
        ForeignKey("learning_plans.id"), nullable=True
    )
    trigger_session_id: Mapped[str | None] = mapped_column(
        ForeignKey("assessment_sessions.id"), nullable=True
    )
    encrypted_changes: Mapped[str] = mapped_column(Text)


class VoiceConsent(Base):
    __tablename__ = "voice_consents"
    user_id: Mapped[str] = mapped_column(ForeignKey("users.id"), primary_key=True)
    enabled: Mapped[bool] = mapped_column(Boolean, default=False)
    revision: Mapped[int] = mapped_column(Integer, default=1)


class TranscriptionResult(Base):
    __tablename__ = "transcription_results"
    operation_id: Mapped[str] = mapped_column(
        ForeignKey("interview_operations.id"), primary_key=True
    )
    consent_revision: Mapped[int] = mapped_column(Integer)
    phase: Mapped[str] = mapped_column(String(16), default="uploading")
    encrypted_payload: Mapped[str | None] = mapped_column(Text, nullable=True)
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), index=True)
    deadline_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    clock_restored: Mapped[bool] = mapped_column(Boolean, default=False)
    excluded_seconds: Mapped[int] = mapped_column(Integer, default=0)
