from typing import Literal

from pydantic import BaseModel, Field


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


class InterviewerOutput(BaseModel):
    question: str = Field(min_length=1, max_length=2000)


class CriterionEvaluation(BaseModel):
    criterion_id: str
    score: float = Field(ge=0.0, le=1.0)
    start_offset: int = Field(ge=0)
    end_offset: int = Field(ge=0)
    quote: str


class EvaluatorOutput(BaseModel):
    criteria: list[CriterionEvaluation]
    reliability: float = Field(ge=0.0, le=1.0)
    detected_gaps: list[str] = Field(default_factory=list)
    possible_misconceptions: list[str] = Field(default_factory=list)
    contradiction_signals: list[str] = Field(default_factory=list)
    answer_completeness: float = Field(default=0.5, ge=0.0, le=1.0)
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
    mode: Literal["adaptive_role", "project_deep_dive"]
    intent: str
    target_difficulty: float = Field(ge=0.0, le=1.0)
    project: dict[str, object] | None = None
    question_number: int = Field(default=1, ge=1)
    previous_answer_excerpt: str = Field(default="", max_length=1600)
    follow_up_signals: dict[str, object] = Field(default_factory=dict)
    previous_evidence: list[str] = Field(default_factory=list)
    previous_questions: list[str] = Field(default_factory=list)
    retry_feedback: list[str] = Field(default_factory=list)


class ReportOutput(BaseModel):
    narrative: str = Field(min_length=20, max_length=6000)
