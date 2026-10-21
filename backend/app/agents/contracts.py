from typing import Literal, cast

from pydantic import BaseModel, Field, field_validator, model_validator


class ProfileProject(BaseModel):
    name: str
    description: str = ""
    technologies: list[str] = Field(default_factory=list)
    contribution: str = ""
    architecture: str = ""
    outcomes: list[str] = Field(default_factory=list)
    metrics: list[str] = Field(default_factory=list)
    uncertainties: list[str] = Field(default_factory=list)
    span_ids: list[str] = Field(min_length=1)


class ProfileFact(BaseModel):
    kind: str
    text: str
    span_ids: list[str] = Field(min_length=1)


class CandidateProfileOutput(BaseModel):
    facts: list[ProfileFact] = Field(default_factory=list)
    projects: list[ProfileProject] = Field(default_factory=list)


class InterviewBlueprintOutput(BaseModel):
    competency_ids: list[str]
    project_probe_span_ids: list[str] = Field(default_factory=list)
    context_policy: Literal["incumbent", "none", "50/50", "70/30", "80/20"] = "incumbent"


class InterviewerOutput(BaseModel):
    question: str = Field(min_length=1, max_length=2000)


class AnswerEvidenceSpan(BaseModel):
    start_offset: int = Field(default=0, ge=0)
    end_offset: int = Field(default=0, ge=0)
    quote: str = ""


class CriterionEvaluation(AnswerEvidenceSpan):
    criterion_id: str
    score: float | None = Field(default=None, ge=0.0, le=1.0)
    # 'observed' retains old payload readability; new prompts request explicit
    # judgments. Neither a model judgment nor a verbatim quote proves correctness.
    evidence_status: Literal[
        "observed", "supported", "contradicted", "partial", "unobserved", "ambiguous"
    ] = "observed"
    additional_evidence: list[AnswerEvidenceSpan] = Field(default_factory=list, max_length=5)

    @model_validator(mode="before")
    @classmethod
    def abstain_when_inconsistent(cls, value: object) -> object:
        """Degrade a criterion that lacks a score or verbatim quote to an abstention
        instead of rejecting the whole evaluation. Abstentions never score."""
        if not isinstance(value, dict):
            return value
        status = value.get("evidence_status", "observed")
        score, quote = value.get("score"), value.get("quote")
        if status in {"unobserved", "ambiguous"}:
            # Abstentions that carry a score or fabricated evidence still reject.
            return value
        has_quote = isinstance(quote, str) and bool(quote.strip())
        number = (
            float(score) if isinstance(score, int | float) and not isinstance(score, bool) else None
        )
        # A judgment that contradicts its own score (supported below 0.5, contradicted
        # above 0.5) is not repaired: that model confusion still rejects the evaluation.
        if number is None or not has_quote:
            return {
                "criterion_id": value.get("criterion_id"),
                "evidence_status": "ambiguous",
                "score": None,
                "quote": "",
                "start_offset": 0,
                "end_offset": 0,
                "additional_evidence": [],
            }
        return value

    @model_validator(mode="after")
    def consistent_observation(self) -> "CriterionEvaluation":
        if self.evidence_status in {"unobserved", "ambiguous"}:
            if self.score is not None:
                raise ValueError("Abstentions cannot carry a numeric score")
            if self.evidence_status == "unobserved" and (
                self.quote or self.start_offset or self.end_offset or self.additional_evidence
            ):
                raise ValueError("Unobserved criteria cannot claim answer evidence")
        elif self.score is None or not self.quote.strip():
            raise ValueError("Scored observations require a score and verbatim evidence")
        if self.evidence_status == "supported" and self.score is not None and self.score < 0.5:
            raise ValueError("Supported judgment conflicts with a below-midpoint score")
        if self.evidence_status == "contradicted" and self.score is not None and self.score > 0.5:
            raise ValueError("Contradicted judgment conflicts with an above-midpoint score")
        return self


class ConflictResolution(BaseModel):
    conflict_id: str
    reconciled: bool
    start_offset: int = Field(ge=0)
    end_offset: int = Field(ge=0)
    quote: str


class DiagnosticReference(BaseModel):
    kind: Literal["gap", "misconception", "contradiction"]
    criterion_id: str
    start_offset: int = Field(ge=0)
    end_offset: int = Field(ge=0)
    quote: str = Field(min_length=1, max_length=2000)
    earlier_evidence_id: str | None = None


class EvaluatorOutput(BaseModel):
    criteria: list[CriterionEvaluation]
    # Independently validated proposals; malformed optional context cannot reject scores.
    topic_proposals: list[dict[str, object]] = Field(default_factory=list, max_length=8)

    @field_validator("topic_proposals", mode="before")
    @classmethod
    def bounded_context(cls, value: object) -> list[dict[str, object]]:
        if not isinstance(value, list):
            return []
        return [cast(dict[str, object], item) for item in value if isinstance(item, dict)][:8]

    reliability: float = Field(ge=0.0, le=1.0)
    # Items are validated independently: one bad diagnostic must not destroy
    # otherwise usable criterion evidence. Free-form legacy lists are untrusted.
    diagnostics: list[dict[str, object]] = Field(default_factory=list, max_length=20)
    detected_gaps: list[str] = Field(default_factory=list)
    possible_misconceptions: list[str] = Field(default_factory=list)
    contradiction_signals: list[str] = Field(default_factory=list)
    answer_completeness: float = Field(default=0.5, ge=0.0, le=1.0)
    conflict_resolutions: list[ConflictResolution] = Field(default_factory=list)
    follow_up_intents: list[
        Literal[
            "deepen",
            "increase_difficulty",
            "verify_gap",
            "resolve_contradiction",
            "switch_competency",
            "switch_dimension",
            "project_probe",
            "verify_claim",
            "probe_tradeoff",
            "debug_failure",
            "validate_outcome",
        ]
    ] = Field(default_factory=list)

    @model_validator(mode="after")
    def abstention_reliability(self) -> "EvaluatorOutput":
        # Confidence in observed judgments is zero when nothing was observed, whatever
        # number the model wrote; an abstention cannot raise a score.
        if self.criteria and all(c.score is None for c in self.criteria):
            self.reliability = 0.0
        return self


class PlannerActionOutput(BaseModel):
    action: Literal[
        "deepen",
        "increase_difficulty",
        "verify_gap",
        "resolve_contradiction",
        "switch_competency",
        "switch_dimension",
        "project_probe",
        "verify_claim",
        "probe_tradeoff",
        "debug_failure",
        "validate_outcome",
        "finish",
    ]
    target_competency_id: str
    target_difficulty: float = Field(ge=0.0, le=1.0)
    reason_codes: list[str] = Field(default_factory=list, max_length=5)


class DynamicQuestionRequest(BaseModel):
    context_title: str
    competency_id: str
    competency_definition: str
    rubric_ids: list[str]
    mode: Literal["adaptive_role", "project_deep_dive", "combined_adaptive"]
    intent: str
    target_difficulty: float = Field(ge=0.0, le=1.0)
    project: dict[str, object] | None = None
    question_number: int = Field(default=1, ge=1)
    previous_answer_excerpt: str = Field(default="", max_length=1600)
    follow_up_signals: dict[str, object] = Field(default_factory=dict)
    previous_evidence: list[str] = Field(default_factory=list)
    previous_questions: list[str] = Field(default_factory=list)
    retry_feedback: list[str] = Field(default_factory=list)
    assessment_objective: dict[str, object] = Field(default_factory=dict)
    evaluation_criteria: list[dict[str, object]] = Field(default_factory=list)
    confirmed_resume_claims: list[dict[str, object]] = Field(default_factory=list, max_length=5)
    wording_requirements: dict[str, object] = Field(default_factory=dict)


class ReportSection(BaseModel):
    competency_id: str
    classification: str
    explanation: str = Field(min_length=1, max_length=2000)
    evidence_indices: list[int] = Field(default_factory=list, max_length=10)


class ReportOutput(BaseModel):
    # Legacy free prose remains parseable but cannot pass application acceptance.
    narrative: str = Field(default="", max_length=6000)
    sections: list[ReportSection] = Field(default_factory=list, max_length=24)
