import json

import httpx
import pytest
from app.agents.contracts import InterviewerOutput
from app.agents.deepseek import AgentRole
from app.config import get_settings


@pytest.mark.parametrize("role", list(AgentRole))
def test_paid_calls_never_retry_or_reroute_after_format_rejection(
    monkeypatch, role, metered_adapter
):
    monkeypatch.setenv("INTERVIEWFORGE_DEEPSEEK_API_KEY", "offline-key")
    monkeypatch.setenv("INTERVIEWFORGE_INFERENCE_BUDGET_REQUESTS", "30")
    monkeypatch.setenv("INTERVIEWFORGE_INFERENCE_BUDGET_MICRO_USD", "0")
    get_settings.cache_clear()
    bodies = []

    async def transport(request):
        body = json.loads(request.content)
        bodies.append(body)
        assert request.url.host == "api.deepseek.com"
        assert "provider" not in body
        assert body["response_format"] == {"type": "json_object"}
        return httpx.Response(400)

    adapter = metered_adapter(httpx.MockTransport(transport))
    try:
        result = adapter.invoke(role, "offline contract", "offline input", InterviewerOutput, True)
        assert len(bodies) == result.request_count == 1
        assert result.payload is None and result.http_status == 400
    finally:
        adapter.close()
        get_settings.cache_clear()
