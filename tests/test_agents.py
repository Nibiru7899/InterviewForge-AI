from app.agents.contracts import CandidateProfileOutput
from app.agents.openrouter import AgentRole, InvocationResult, parse_non_strict_json
from app.agents.services import (
    evaluate_answer,
    phrase_question,
    plan_interview,
    profile_resume,
    write_report,
)
from pydantic import BaseModel


class RecordingAdapter:
    def __init__(self) -> None:
        self.calls: list[tuple[AgentRole, bool, str]] = []

    def invoke(
        self,
        role: AgentRole,
        system_prompt: str,
        user_prompt: str,
        output_type: type[BaseModel],
        strict_schema: bool,
    ) -> InvocationResult:
        del system_prompt, output_type
        self.calls.append((role, strict_schema, user_prompt))
        return InvocationResult(None, "offline-fake", "fallback", "test", 0)


def test_all_five_agent_contracts_use_expected_output_mode() -> None:
    fake = RecordingAdapter()
    profile = CandidateProfileOutput()
    profile_resume(fake, "redacted text", [{"id": "span-1"}])
    plan_interview(fake, ["backend.python"], profile)
    phrase_question(fake, "Explain a trade-off.")
    evaluate_answer(fake, "Question", "Answer", "[]")
    write_report(fake, "validated facts")
    assert [(role, strict) for role, strict, _ in fake.calls] == [
        (AgentRole.PROFILE, False),
        (AgentRole.PLANNER, True),
        (AgentRole.INTERVIEWER, False),
        (AgentRole.EVALUATOR, True),
        (AgentRole.REPORT, False),
    ]
    assert "redacted text" in fake.calls[0][2]


def test_malformed_non_strict_output_is_rejected() -> None:
    assert parse_non_strict_json("not-json", CandidateProfileOutput) is None
