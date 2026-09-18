from enum import StrEnum


class InterviewPolicy(StrEnum):
    FIXED = "fixed"
    LEGACY_HEURISTIC = "legacy_heuristic"
    OPTIMIZED_ADAPTIVE = "optimized_adaptive"


class PolicyNotAvailableError(RuntimeError):
    """Selection policies intentionally arrive with the adaptive engine in checkpoint two."""


class QuestionPolicy:
    def select_next_question(self) -> None:
        raise PolicyNotAvailableError("Question selection is not available until checkpoint two.")
