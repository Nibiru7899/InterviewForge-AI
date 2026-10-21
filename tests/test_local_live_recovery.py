import asyncio
import time
from types import SimpleNamespace

import httpx
import pytest
from app.agents import budget
from app.agents.contracts import InterviewerOutput
from app.agents.deepseek import AgentRole, deadline_seconds, shared_deadline
from app.application.interviews import _generation_message
from app.config import get_settings


def test_configured_timeout_is_honored_but_cannot_escape_outer_deadline(monkeypatch):
    monkeypatch.setenv("INTERVIEWFORGE_MODEL_TIMEOUT_SECONDS", "35")
    get_settings.cache_clear()
    assert deadline_seconds(AgentRole.PROFILE) == 35
    assert deadline_seconds(AgentRole.INTERVIEWER) == 35
    with shared_deadline(0.03):
        assert 0 < deadline_seconds(AgentRole.PROFILE) <= 0.031
    monkeypatch.setenv("INTERVIEWFORGE_MODEL_TIMEOUT_SECONDS", "500")
    get_settings.cache_clear()
    assert deadline_seconds(AgentRole.PROFILE) == 60


def test_configured_timeout_applies_to_real_adapter_execution(monkeypatch, metered_adapter):
    monkeypatch.setenv("INTERVIEWFORGE_DEEPSEEK_API_KEY", "offline-test")
    monkeypatch.setenv("INTERVIEWFORGE_MODEL_TIMEOUT_SECONDS", "0.005")
    get_settings.cache_clear()

    calls = []

    async def response(request):
        calls.append(request)
        assert request.extensions["timeout"]["read"] == 0.005
        await asyncio.sleep(0.005)
        raise httpx.ReadTimeout("synthetic configured timeout", request=request)

    adapter = metered_adapter(httpx.MockTransport(response))
    try:
        # Explicit outer operation still bounds execution even if HTTP settings change.
        with shared_deadline(1):
            start = time.monotonic()
            result = adapter.invoke(
                AgentRole.INTERVIEWER, "offline", "offline", InterviewerOutput, False
            )
            assert result.failure_code == "timeout" and time.monotonic() - start < 0.6
            assert len(calls) == 1
    finally:
        adapter.close()


def test_unknown_hold_makes_advisory_readiness_unavailable(monkeypatch):
    settings = SimpleNamespace(
        inference_global_concurrency=1,
        inference_budget_requests=30,
        inference_budget_tokens=2000000,
        inference_budget_micro_usd=0,
    )
    row = SimpleNamespace(frozen=False, policy_hash="same", requests=1, tokens=514500, micro_usd=0)

    class Database:
        def __enter__(self):
            return self

        def __exit__(self, *args):
            pass

        def get_bind(self):
            return SimpleNamespace(dialect=SimpleNamespace(name="postgresql"))

        def get(self, *args):
            return row

        def scalar(self, query):
            return 1

    monkeypatch.setattr(budget, "SessionLocal", Database)
    monkeypatch.setattr(budget, "_limits", lambda: None)
    monkeypatch.setattr(budget, "get_settings", lambda: settings)
    monkeypatch.setattr(budget, "policy_hash", lambda: "same")
    assert not budget.readiness()
    settings.inference_global_concurrency = 2
    assert budget.readiness()
    assert (row.requests, row.tokens, row.micro_usd) == (1, 514500, 0)


@pytest.mark.parametrize(
    "reason", ["timeout", "candidate_limit", "budget_unavailable", "rate_limited"]
)
def test_hosted_failure_is_not_described_as_offline(reason):
    message = _generation_message(reason, True)
    assert "offline" not in message.casefold() and "standard interview question" in message
