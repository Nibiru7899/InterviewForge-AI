"""Extensions to the existing AgentCall ledger; no candidate content is retained."""

from dataclasses import asdict

from app.agents.deepseek import InvocationResult
from app.infrastructure.models import AgentAttempt


def call_metadata(result: InvocationResult) -> dict[str, object]:
    return {
        "prompt_version": result.prompt_version,
        "prompt_characters": result.prompt_characters,
        "request_bytes": result.request_bytes,
        # Cache, finish and reasoning metrics are runtime observations (logs only);
        # the historical attempt table is unchanged.
        "attempts": [
            AgentAttempt(
                **{
                    key: value
                    for key, value in asdict(attempt).items()
                    if key
                    not in {
                        "prompt_cache_hit_tokens",
                        "prompt_cache_miss_tokens",
                        "finish_reason",
                        "reasoning_tokens",
                    }
                }
            )
            for attempt in result.attempts
        ],
    }
