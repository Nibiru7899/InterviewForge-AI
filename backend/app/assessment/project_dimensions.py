from dataclasses import dataclass

from app.assessment.questions import QuestionDefinition, RubricCriterion


@dataclass(frozen=True)
class ProjectDimension:
    id: str
    name: str
    definition: str
    importance: float
    version: str = "v1.0"


PROJECT_DIMENSIONS = (
    ProjectDimension(
        "project.ownership",
        "Ownership",
        "Personal contribution and boundaries of responsibility.",
        1.0,
    ),
    ProjectDimension(
        "project.architecture",
        "Architecture",
        "End-to-end structure, data flow, and component responsibilities.",
        0.95,
    ),
    ProjectDimension(
        "project.technical-depth",
        "Technical depth",
        "Understanding of the confirmed technologies and implementation details.",
        0.95,
    ),
    ProjectDimension(
        "project.decisions",
        "Decision-making",
        "Reasons, alternatives, constraints, and technical trade-offs.",
        0.85,
    ),
    ProjectDimension(
        "project.debugging",
        "Debugging and failure handling",
        "Diagnosis, recovery, edge cases, and operational failures.",
        0.85,
    ),
    ProjectDimension(
        "project.validation",
        "Validation and outcomes",
        "Testing, measurements, results, limitations, and evidence of success.",
        0.80,
    ),
)


def _question(dimension: ProjectDimension, template: str, family: str) -> QuestionDefinition:
    return QuestionDefinition(
        id=f"{dimension.id}.{family}.v1",
        version=dimension.version,
        role_id="project-only",
        primary_competency_id=dimension.id,
        secondary_competencies=(),
        question_family=family,
        novelty_family=f"{dimension.id}.{family}",
        template=template,
        difficulty=0.55,
        estimated_seconds=210,
        information_value=0.85,
        discrimination=0.75,
        prerequisites=(),
        rubric=(
            RubricCriterion(
                "specificity", 0.35, "Uses specific, internally consistent project evidence."
            ),
            RubricCriterion("reasoning", 0.35, "Explains reasoning, constraints, or trade-offs."),
            RubricCriterion(
                "verification", 0.30, "Explains how the claim or outcome was verified."
            ),
        ),
    )


PROJECT_QUESTIONS = (
    _question(
        PROJECT_DIMENSIONS[0],
        "For {project}, what did you personally build, and where did your "
        "responsibility begin and end?",
        "ownership",
    ),
    _question(
        PROJECT_DIMENSIONS[1],
        "Walk me through {project} end to end, including how its confirmed "
        "components exchange data.",
        "system-flow",
    ),
    _question(
        PROJECT_DIMENSIONS[2],
        "Choose one confirmed technology in {project} and explain the hardest "
        "implementation detail you handled with it.",
        "implementation",
    ),
    _question(
        PROJECT_DIMENSIONS[3],
        "What important design choice did you make in {project}, which alternative "
        "did you reject, and why?",
        "tradeoff",
    ),
    _question(
        PROJECT_DIMENSIONS[4],
        "Describe a real or plausible failure in {project}; how would you isolate "
        "its cause and recover safely?",
        "failure",
    ),
    _question(
        PROJECT_DIMENSIONS[5],
        "How did you verify that {project} worked, and what limitation or result "
        "would you improve next?",
        "validation",
    ),
)


def get_project_dimension(dimension_id: str) -> ProjectDimension | None:
    return next((item for item in PROJECT_DIMENSIONS if item.id == dimension_id), None)
