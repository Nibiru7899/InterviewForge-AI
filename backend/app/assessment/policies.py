from enum import StrEnum


class InterviewPolicy(StrEnum):
    FIXED = "fixed"
    LEGACY_HEURISTIC = "legacy_heuristic"
    OPTIMIZED_ADAPTIVE = "optimized_adaptive"
