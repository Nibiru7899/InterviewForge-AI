import json
from contextlib import contextmanager, nullcontext

import httpx
import pytest
from app.agents import budget
from app.agents.contracts import InterviewerOutput
from app.agents.deepseek import AgentRole, DeepSeekAdapter, model_readiness
from app.config import Settings, get_settings
from app.infrastructure.database import SessionLocal
from app.infrastructure.models import Consent, InferenceBudget, InferenceReservation, User
from pydantic import ValidationError
from sqlalchemy import select


@pytest.fixture
def local_testing(monkeypatch):
    monkeypatch.setenv("INTERVIEWFORGE_ENVIRONMENT", "development")
    monkeypatch.setenv("INTERVIEWFORGE_ALLOW_PAID_MODELS", "true")
    monkeypatch.setenv("INTERVIEWFORGE_ENFORCE_INFERENCE_BUDGET", "false")
    monkeypatch.setenv("INTERVIEWFORGE_DEEPSEEK_API_KEY", "synthetic-key")
    # Zero allowance and an unconfigured policy must not block this explicit local mode.
    monkeypatch.setenv("INTERVIEWFORGE_INFERENCE_BUDGET_REQUESTS", "0")
    monkeypatch.setenv("INTERVIEWFORGE_INFERENCE_BUDGET_TOKENS", "0")
    monkeypatch.setenv("INTERVIEWFORGE_INFERENCE_BUDGET_MODELS", "{}")
    get_settings.cache_clear()
    with SessionLocal() as db:
        db.add(User(id="local-owner", email="local@example.test", password_hash="synthetic"))
        db.add(Consent(user_id="local-owner", hosted_processing=True))
        db.add(InferenceBudget(id="application", policy_hash="retained", requests=1, tokens=900))
        db.flush()
        db.add(
            InferenceReservation(
                id="retained-unknown",
                budget_id="application",
                user_id="local-owner",
                attempt_key="retained",
                model_id="example/model:free",
                policy={},
                tokens=900,
                micro_usd=0,
                state="unknown",
            )
        )
        db.commit()

    @contextmanager
    def synthetic_transaction():
        with SessionLocal() as db:
            yield db

    # Exercise real consent/lease queries against synthetic SQLite; no PostgreSQL lock needed.
    monkeypatch.setattr(budget, "_transaction", synthetic_transaction)
    monkeypatch.setattr(budget, "provider_lifecycle_guard", nullcontext)
    requests = []

    def response(request):
        requests.append(request)
        return httpx.Response(
            200,
            json={
                "model": get_settings().model_interviewer,
                "choices": [
                    {"message": {"content": '{"question":"Explain a Linux process state?"}'}}
                ],
                "usage": {"prompt_tokens": 10, "completion_tokens": 8, "cost": 0},
            },
        )

    adapter = DeepSeekAdapter(httpx.MockTransport(response))
    assert not adapter._unmetered_test  # This must exercise the real ownership path.
    token = budget.identity.set(budget.Identity("local-owner", "synthetic-work"))
    try:
        yield adapter, requests
    finally:
        budget.identity.reset(token)
        adapter.close()


def invoke(adapter):
    return adapter.invoke(AgentRole.INTERVIEWER, "synthetic", "synthetic", InterviewerOutput, False)


def test_local_override_allows_http_without_changing_prior_liabilities(local_testing, monkeypatch):
    adapter, requests = local_testing

    def forbidden(*args):
        raise AssertionError("Local override must not reserve or settle the old budget")

    for method in ("reserve", "dispatch", "finalize", "request_input_cap"):
        monkeypatch.setattr(budget, method, forbidden)
    result = invoke(adapter)
    assert result.failure_code is None and result.request_count == 1
    assert result.prompt_tokens == 10 and result.completion_tokens == 8
    body = json.loads(requests[0].content)
    assert "provider" not in body
    assert body["model"] == "deepseek-flash"
    assert body["thinking"] == {"type": "disabled"}
    with SessionLocal() as db:
        ledger = db.get(InferenceBudget, "application")
        hold = db.get(InferenceReservation, "retained-unknown")
        assert (ledger.requests, ledger.tokens, ledger.policy_hash) == (1, 900, "retained")
        assert (hold.state, hold.tokens) == ("unknown", 900)


@pytest.mark.parametrize("denial", ["revoked_consent", "missing_identity", "invalid_lease"])
def test_local_override_still_denies_unauthorized_calls(local_testing, denial):
    adapter, requests = local_testing
    if denial == "revoked_consent":
        with SessionLocal() as db:
            db.scalar(select(Consent)).hosted_processing = False
            db.commit()
    token = None
    if denial == "missing_identity":
        token = budget.identity.set(None)
    elif denial == "invalid_lease":
        token = budget.identity.set(
            budget.Identity("local-owner", "work", ("missing-operation", "missing-lease"))
        )
    try:
        result = invoke(adapter)
        assert result.failure_code in {"hosted_not_authorized", "budget_unavailable"}
        assert result.request_count == 0 and not requests
    finally:
        if token is not None:
            budget.identity.reset(token)


def test_enforcement_still_blocks_by_default(local_testing, monkeypatch):
    adapter, requests = local_testing
    monkeypatch.delenv("INTERVIEWFORGE_ENFORCE_INFERENCE_BUDGET")
    get_settings.cache_clear()
    assert get_settings().enforce_inference_budget
    result = invoke(adapter)
    assert result.failure_code == "budget_exhausted" and not requests


def test_local_readiness_does_not_require_budget_headroom(local_testing, monkeypatch):
    def forbidden():
        raise AssertionError("Disabled admission must not consult cumulative budget")

    monkeypatch.setattr(budget, "readiness", forbidden)
    status = model_readiness()
    assert status["budget_admission"] == "disabled_for_local_testing"
    assert all(agent["ready"] for agent in status["agents"].values())


def test_production_cannot_disable_budget_enforcement():
    with pytest.raises(ValidationError, match="Production requires AI budget enforcement"):
        Settings(_env_file=None, environment="production", enforce_inference_budget=False)


def test_populated_deepseek_key_requires_explicit_paid_optin():
    with pytest.raises(ValidationError, match="explicit INTERVIEWFORGE_ALLOW_PAID_MODELS"):
        Settings(
            _env_file=None,
            environment="development",
            deepseek_api_key="synthetic-key",
            allow_paid_models=False,
        )


def test_deepseek_supported_models_and_pinned_endpoint():
    settings = Settings(_env_file=None, deepseek_api_key="", allow_paid_models=False)
    assert (
        settings.model_profile
        == settings.model_interviewer
        == settings.model_report
        == "deepseek-flash"
    )
    assert settings.model_planner == settings.model_evaluator == "deepseek-v4-pro"
    for endpoint in (
        "https://attacker.example",
        "http://api.deepseek.com",
        "https://api.deepseek.com/redirect",
        "https://api.deepseek.com/#fragment",
    ):
        with pytest.raises(ValidationError, match="official DeepSeek"):
            Settings(_env_file=None, deepseek_api_key="", deepseek_base_url=endpoint)
