"""Real admission for fake HTTP: isolated retained PostgreSQL schemas, never live funds."""

import json
import os
from uuid import uuid4

import httpx
import pytest
from app.agents import budget
from app.agents.deepseek import AgentRole, DeepSeekAdapter, configured_model
from app.agents.provider import owned_adapter
from app.config import get_settings
from app.infrastructure.database import Base
from app.infrastructure.models import (
    Consent,
    InferenceBudget,
    InferenceReceipt,
    InferenceReservation,
    InferenceSlotRelease,
    User,
)
from sqlalchemy import create_engine, select
from sqlalchemy.engine import make_url
from sqlalchemy.orm import sessionmaker
from sqlalchemy.schema import CreateSchema


@pytest.fixture
def metered_adapter(monkeypatch, isolated_database):
    url = make_url(os.environ["INTERVIEWFORGE_TEST_BUDGET_DATABASE_URL"])
    assert url.host == "127.0.0.1" and url.port in {18094, 18098}
    assert url.database == "recovery_disposable"
    assert os.environ.get("RECOVERY_DISPOSABLE") == "approved-synthetic-only"
    schema = "phase3a_transport_" + uuid4().hex[:16]
    admin = create_engine(url, connect_args={"connect_timeout": 5})
    with admin.begin() as connection:
        connection.execute(CreateSchema(schema))
    admin.dispose()
    engine = create_engine(
        url, connect_args={"options": f"-csearch_path={schema}", "connect_timeout": 5}
    )
    Base.metadata.create_all(
        engine,
        tables=[
            model.__table__
            for model in (
                User,
                Consent,
                InferenceBudget,
                InferenceReservation,
                InferenceReceipt,
                InferenceSlotRelease,
            )
        ],
    )
    factory = sessionmaker(engine, expire_on_commit=False)
    monkeypatch.setattr(budget, "SessionLocal", factory)
    settings = {
        "ENVIRONMENT": "development",
        "INFERENCE_BUDGET_REQUESTS": "30",
        "INFERENCE_BUDGET_TOKENS": "3000000",
        "INFERENCE_BUDGET_MICRO_USD": "0",
        "INFERENCE_CANDIDATE_REQUESTS": "30",
        "INFERENCE_CANDIDATE_CONCURRENCY": "8",
        "INFERENCE_GLOBAL_CONCURRENCY": "8",
        "INFERENCE_REQUEST_BOUNDS": "{}",
    }
    for key, value in settings.items():
        monkeypatch.setenv("INTERVIEWFORGE_" + key, value)
    get_settings.cache_clear()
    policies = {
        configured_model(role): dict(
            certified=True, input_cap=65536, output_cap=4000, input_rate=0, output_rate=0, fee=0
        )
        for role in AgentRole
    }
    monkeypatch.setenv("INTERVIEWFORGE_INFERENCE_BUDGET_MODELS", json.dumps(policies))
    get_settings.cache_clear()
    uid = str(uuid4())
    with factory() as db:
        db.add(User(id=uid, email=uid + "@example.com", password_hash="synthetic"))
        db.flush()
        db.add(Consent(user_id=uid, hosted_processing=True))
        db.commit()
    adapters = []

    class Metered:
        def __init__(self, transport):
            assert isinstance(transport, httpx.MockTransport), "Only fake HTTP is authorized"
            self.raw = DeepSeekAdapter(transport)
            assert not self.raw._unmetered_test
            self.owned = owned_adapter(self.raw, uid, uuid4().hex)
            self.closed = False

        def invoke(self, *args, **kwargs):
            return self.owned.invoke(*args, **kwargs)

        def close(self):
            if not self.closed:
                self.raw.close()
                assert not self.raw._invocations
                assert not self.raw._thread.is_alive()
                self.closed = True

    def create(transport):
        # Initialize after the test's settings overrides, before its first request.
        with factory() as db:
            initialized = db.get(InferenceBudget, "application") is not None
        if not initialized:
            budget.initialize()
        adapter = Metered(transport)
        adapters.append(adapter)
        return adapter

    yield create
    for adapter in adapters:
        adapter.close()
    with factory() as db:
        rows = list(db.scalars(select(InferenceReservation)))
        ledger = db.get(InferenceBudget, "application")
        assert ledger and rows, "The fake HTTP tests must exercise durable admission"
        assert ledger.requests == len(rows)
        assert ledger.tokens == sum(r.tokens for r in rows if r.state != "cancelled")
        assert ledger.micro_usd == sum(r.micro_usd for r in rows if r.state != "cancelled")
        assert all(r.state in {"settled", "unknown", "cancelled"} for r in rows)
        for row in rows:
            if row.state == "unknown":
                assert row.tokens == row.policy["input_cap"] + row.policy["output_cap"]
    engine.dispose()
