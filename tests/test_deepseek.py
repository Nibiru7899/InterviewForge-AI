import json

import httpx
import pytest
from app.agents.deepseek import AgentRole, DeepSeekAdapter, model_readiness, shared_deadline
from app.config import get_settings
from pydantic import BaseModel


class Output(BaseModel):
    question: str


def completion(
    model="deepseek-flash", content='{"question":"Explain a Linux process state."}', **usage
):
    return httpx.Response(
        200,
        json={
            "id": "safe-provider-id",
            "model": model,
            "choices": [{"message": {"content": content, "reasoning_content": "not persisted"}}],
            "usage": {"prompt_tokens": 100, "completion_tokens": 20, **usage},
        },
    )


@pytest.fixture
def adapter_factory(monkeypatch):
    monkeypatch.setenv("INTERVIEWFORGE_ENVIRONMENT", "test")
    monkeypatch.setenv("INTERVIEWFORGE_ALLOW_PAID_MODELS", "true")
    monkeypatch.setenv("INTERVIEWFORGE_DEEPSEEK_API_KEY", "synthetic-test-key")
    get_settings.cache_clear()
    adapters = []

    def create(handler):
        adapter = DeepSeekAdapter(httpx.MockTransport(handler))
        adapters.append(adapter)
        return adapter

    yield create
    for adapter in adapters:
        adapter.close()
    get_settings.cache_clear()


@pytest.mark.parametrize("role", list(AgentRole))
def test_five_roles_use_deepseek_with_bounded_thinking_and_json(adapter_factory, role):
    thinking = role is AgentRole.PLANNER
    pro = role in {AgentRole.PLANNER, AgentRole.EVALUATOR}

    def handler(request):
        body = json.loads(request.content)
        assert str(request.url) == "https://api.deepseek.com/chat/completions"
        assert request.headers["Authorization"] == "Bearer synthetic-test-key"
        assert body["model"] == ("deepseek-v4-pro" if pro else "deepseek-flash")
        assert body["thinking"] == {"type": "enabled" if thinking else "disabled"}
        assert body["response_format"] == {"type": "json_object"}
        assert 0 < body["max_tokens"] <= 3600
        assert body["stream"] is False
        assert "provider" not in body and "reasoning" not in body
        assert "JSON" in body["messages"][0]["content"]
        assert "properties" in body["messages"][0]["content"]
        if role is AgentRole.INTERVIEWER:
            schema = json.loads(body["messages"][0]["content"].split("output schema: ", 1)[1])
            question = schema["properties"]["question"]
            assert question["minLength"] == 20 and question["maxLength"] == 600
            assert question["pattern"] == r"^[^?]*\?[^?]*$"
        if thinking:
            assert body["reasoning_effort"] == "low"
            assert "temperature" not in body
        else:
            assert "reasoning_effort" not in body
        return completion(body["model"])

    result = adapter_factory(handler).invoke(
        role, "Stable instructions", "Candidate data", Output, True
    )
    assert result.outcome == "success" and result.payload.question.startswith("Explain")
    assert result.request_count == 1 and result.attempts[0].schema_valid
    assert "reasoning_content" not in repr(result)


def test_stable_prefix_reused_and_cache_usage_exposed_without_response_reuse(adapter_factory):
    bodies = []

    def handler(request):
        bodies.append(json.loads(request.content))
        return completion(prompt_cache_hit_tokens=64, prompt_cache_miss_tokens=36)

    adapter = adapter_factory(handler)
    for user in ("First candidate", "Different candidate"):
        result = adapter.invoke(
            AgentRole.PROFILE, "Stable extraction instructions", user, Output, False
        )
        assert result.prompt_cache_hit_tokens == 64
        assert result.prompt_cache_miss_tokens == 36
        assert result.attempts[0].prompt_cache_hit_tokens == 64
    assert len(bodies) == 2
    assert bodies[0]["messages"][0] == bodies[1]["messages"][0]
    assert bodies[0]["messages"][1] != bodies[1]["messages"][1]


@pytest.mark.parametrize(
    "status,failure",
    [(429, "rate_limited"), (503, "model_unavailable"), (401, "provider_rejected")],
)
def test_paid_http_failure_has_one_attempt_and_no_other_provider(adapter_factory, status, failure):
    calls = []

    def handler(request):
        calls.append(request.url.host)
        return httpx.Response(status)

    result = adapter_factory(handler).invoke(
        AgentRole.EVALUATOR, "Evaluate", "Answer", Output, True
    )
    assert result.failure_code == failure and result.payload is None
    assert calls == ["api.deepseek.com"]
    assert result.request_count == 1


def test_schema_invalid_json_falls_back_without_paid_repair(adapter_factory):
    calls = []

    def handler(request):
        calls.append(request.url.host)
        return completion(content='{"unrelated":"content"}')

    result = adapter_factory(handler).invoke(
        AgentRole.EVALUATOR, "Evaluate", "Answer", Output, True
    )
    assert result.failure_code == "invalid_output"
    assert result.attempts[0].schema_valid is False
    assert len(calls) == 1


def test_output_limit_truncation_is_rejected_and_diagnosed_without_retry(adapter_factory):
    import logging

    class Capture(logging.Handler):
        def __init__(self):
            super().__init__(logging.WARNING)
            self.messages = []

        def emit(self, record):
            self.messages.append(record.getMessage())

    capture, logger = Capture(), logging.getLogger("uvicorn.error")
    calls = []

    def handler(request):
        calls.append(request.url.host)
        return httpx.Response(
            200,
            json={
                "id": "safe-provider-id",
                "model": "deepseek-v4-pro",
                "choices": [
                    {"finish_reason": "length", "message": {"content": '{"question":"Cut'}}
                ],
                "usage": {
                    "prompt_tokens": 100,
                    "completion_tokens": 3600,
                    "completion_tokens_details": {"reasoning_tokens": 3500},
                },
            },
        )

    logger.addHandler(capture)
    previous_level, previous_disabled = logger.level, logger.disabled
    logger.setLevel(logging.WARNING)
    logger.disabled = False  # an earlier test may have configured logging with disabling
    try:
        result = adapter_factory(handler).invoke(
            AgentRole.EVALUATOR, "Evaluate", "Answer", Output, True
        )
    finally:
        logger.removeHandler(capture)
        logger.setLevel(previous_level)
        logger.disabled = previous_disabled
    assert result.payload is None and result.failure_code == "invalid_output"
    assert len(calls) == 1 and result.attempts[0].schema_valid is False
    assert result.attempts[0].finish_reason == "length"
    assert result.attempts[0].reasoning_tokens == 3500
    event = json.loads(capture.messages[-1])
    assert event["finish_reason"] == "length" and event["reasoning_tokens"] == 3500
    assert "Cut" not in capture.messages[-1]


def test_successful_attempt_records_stop_finish_reason(adapter_factory):
    def handler(request):
        return httpx.Response(
            200,
            json={
                "id": "safe-provider-id",
                "model": "deepseek-flash",
                "choices": [
                    {
                        "finish_reason": "stop",
                        "message": {"content": '{"question":"Explain a Linux process state."}'},
                    }
                ],
                "usage": {"prompt_tokens": 10, "completion_tokens": 5},
            },
        )

    result = adapter_factory(handler).invoke(AgentRole.INTERVIEWER, "Q", "Ctx", Output, False)
    assert result.outcome == "success"
    assert result.attempts[0].finish_reason == "stop"
    assert result.attempts[0].reasoning_tokens is None


@pytest.mark.parametrize(
    "content",
    [
        "Explain the ownership boundary?",
        '{"questions":["One?","Two?"]}',
        '{"question":["One?","Two?"]}',
        '{"question":null}',
        '"Explain the ownership boundary?"',
        '```json\n{"question":"Explain the ownership boundary?"}\n```',
    ],
)
def test_interviewer_rejects_wrong_json_schema_instead_of_wrapping_text(adapter_factory, content):
    result = adapter_factory(lambda request: completion(content=content)).invoke(
        AgentRole.INTERVIEWER, "Question", "Synthetic context", Output, False
    )
    assert result.payload is None and result.failure_code == "invalid_output"
    assert result.request_count == 1 and result.attempts[0].schema_valid is False


def test_interviewer_returns_the_json_question_without_rewriting(adapter_factory):
    question = "How would you test ownership before allowing a database write?"
    result = adapter_factory(
        lambda request: completion(content=json.dumps({"question": question}))
    ).invoke(AgentRole.INTERVIEWER, "Question", "Synthetic context", Output, False)
    assert result.outcome == "success" and result.payload.question == question


def test_generation_prompt_and_schema_are_stable_across_candidate_inputs(adapter_factory):
    from app.agents.contracts import DynamicQuestionRequest
    from app.agents.services import generate_question

    bodies = []

    def handler(request):
        bodies.append(json.loads(request.content))
        return completion(content='{"question":"How would you validate resource ownership?"}')

    adapter = adapter_factory(handler)
    for title in ("First synthetic interview", "Different synthetic interview"):
        result = generate_question(
            adapter,
            DynamicQuestionRequest(
                context_title=title,
                competency_id="backend.python",
                competency_definition="Python behavior",
                rubric_ids=["mechanism"],
                mode="adaptive_role",
                intent="deepen",
                target_difficulty=0.5,
            ),
        )
        assert result.outcome == "success"
    first, second = (body["messages"] for body in bodies)
    assert first[0] == second[0] and first[1] != second[1]
    assert "return only that question" not in first[0]["content"]
    assert "of a JSON object" in first[0]["content"]


def test_missing_key_never_makes_request(adapter_factory, monkeypatch):
    adapter = adapter_factory(lambda request: pytest.fail("Missing key must not dispatch"))
    monkeypatch.setenv("INTERVIEWFORGE_DEEPSEEK_API_KEY", "")
    get_settings.cache_clear()
    result = adapter.invoke(AgentRole.PROFILE, "Profile", "Resume", Output, False)
    assert result.failure_code == "missing_api_key" and result.request_count == 0
    assert model_readiness()["configured"] is False


def test_exhausted_shared_deadline_never_dispatches(adapter_factory):
    adapter = adapter_factory(lambda request: pytest.fail("Expired deadline must not dispatch"))
    with shared_deadline(0):
        result = adapter.invoke(AgentRole.INTERVIEWER, "Question", "Context", Output, False)
    assert result.failure_code == "timeout" and result.request_count == 0


def test_timeout_has_one_attempt_and_safe_fallback(adapter_factory):
    async def handler(request):
        raise httpx.ReadTimeout("synthetic provider timeout")

    result = adapter_factory(handler).invoke(
        AgentRole.EVALUATOR, "Evaluate", "Answer", Output, True
    )
    assert result.failure_code == "timeout" and result.request_count == 1
    assert result.attempts[0].outcome == "timeout"


@pytest.mark.parametrize("finish_reason", ["length", "content_filter"])
def test_incomplete_completion_is_rejected_even_when_json_parses(adapter_factory, finish_reason):
    def handler(request):
        response = completion()
        data = response.json()
        data["choices"][0]["finish_reason"] = finish_reason
        return httpx.Response(200, json=data)

    result = adapter_factory(handler).invoke(
        AgentRole.EVALUATOR, "Evaluate", "Answer", Output, True
    )
    assert result.failure_code == "invalid_output" and result.payload is None
    assert result.prompt_tokens == 100 and result.completion_tokens == 20
    assert result.attempts[0].schema_valid is False


def test_cache_observations_do_not_change_persisted_attempt_schema(adapter_factory):
    from app.agents.accounting import call_metadata

    result = adapter_factory(
        lambda request: completion(prompt_cache_hit_tokens=64, prompt_cache_miss_tokens=36)
    ).invoke(AgentRole.PROFILE, "Extract", "Resume", Output, False)
    rows = call_metadata(result)["attempts"]
    assert len(rows) == 1
    assert rows[0].prompt_tokens == 100
    assert rows[0].completion_tokens == 20
    assert not hasattr(rows[0], "prompt_cache_hit_tokens")
    assert result.prompt_cache_hit_tokens == 64
