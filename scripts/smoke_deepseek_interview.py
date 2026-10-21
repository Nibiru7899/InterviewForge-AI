"""Opt-in, five-generation DeepSeek interview in a fresh synthetic PostgreSQL schema."""

import argparse
import asyncio
import io
import json
import logging
import os
import subprocess
import sys
import threading
import time
from pathlib import Path
from uuid import uuid4

import httpx

ROOT = Path(__file__).resolve().parents[1]
CAPS = {"profile": 2500, "planner": 2000, "interviewer": 300, "evaluator": 3600, "report": 1600}
MODELS = {
    role: "deepseek-v4-pro" if role in {"planner", "evaluator"} else "deepseek-flash"
    for role in CAPS
}
RATES = {"deepseek-flash": (300000, 1200000), "deepseek-v4-pro": (1320000, 3960000)}
POLICIES = {
    model: dict(
        certified=True,
        input_cap=1048576,
        output_cap=3600,
        input_rate=rates[0],
        output_rate=rates[1],
        fee=0,
    )
    for model, rates in RATES.items()
}


class SmokeFailure(Exception):
    """Only fixed, non-sensitive diagnostic codes belong in this exception."""


class Gate(httpx.AsyncBaseTransport):
    """One request per logical role; permanently stop after the first failure."""

    def __init__(self, inner):
        self.inner, self.role, self.deadline = inner, None, None
        self.seen, self.records, self.failure = set(), [], None
        self.lock = threading.Lock()

    def stop(self, reason):
        self.failure = self.failure or reason

    def before(self, role):
        if self.failure:
            raise SmokeFailure(self.failure)
        if self.deadline is None or time.monotonic() >= self.deadline:
            self.stop("smoke_deadline")
        elif role in self.seen or len(self.seen) >= 5:
            self.stop("role_or_request_cap")
        if self.failure:
            raise SmokeFailure(self.failure)
        self.role = role

    async def handle_async_request(self, request):
        with self.lock:
            self.before(self.role)
            body = json.loads(request.content)
            if (
                request.method != "POST"
                or str(request.url) != "https://api.deepseek.com/chat/completions"
                or self.role not in CAPS
                or body.get("model") != MODELS[self.role]
                or body.get("max_tokens") != CAPS[self.role]
                or body.get("stream") is not False
                or body.get("tools") is not None
            ):
                self.stop("outbound_contract_rejected")
                raise SmokeFailure(self.failure)
            self.seen.add(self.role)
            record = {
                "role": self.role,
                "model": body["model"],
                "request_bytes": len(request.content),
            }
            self.records.append(record)
        try:
            async with asyncio.timeout(max(0, self.deadline - time.monotonic())):
                response = await self.inner.handle_async_request(request)
                await response.aread()
            record["http_status"] = response.status_code
            if response.status_code != 200:
                self.stop("provider_http_failure")
                return response
            data = response.json()
            usage = data.get("usage") or {}
            for field in ("prompt_tokens", "completion_tokens"):
                value = usage.get(field)
                if type(value) is not int or value < 0:
                    self.stop("provider_usage_unknown")
                else:
                    record[field] = value
            for field in ("prompt_cache_hit_tokens", "prompt_cache_miss_tokens"):
                if type(usage.get(field)) is int:
                    record[field] = usage[field]
            record["returned_model"] = data.get("model")
            record["finish_reason"] = data["choices"][0].get("finish_reason")
            if data.get("model") != body["model"]:
                self.stop("provider_model_mismatch")
            if record["finish_reason"] != "stop":
                self.stop("provider_incomplete_output")
            return response
        except BaseException:
            self.stop("provider_transport_or_envelope_failure")
            raise

    async def aclose(self):
        await self.inner.aclose()


def synthetic_url():
    """Read disposable credentials privately; never inspect the normal database."""
    result = subprocess.run(
        ["docker", "inspect", "interviewforge-complete-audit-http-pg"],
        capture_output=True,
        text=True,
        timeout=15,
        check=True,
    )
    item = json.loads(result.stdout)[0]
    values = dict(value.split("=", 1) for value in item["Config"]["Env"])
    assert values["POSTGRES_DB"] == "recovery_disposable"
    assert any(
        port["HostIp"] == "127.0.0.1" and port["HostPort"] == "18098"
        for port in item["NetworkSettings"]["Ports"]["5432/tcp"]
    )
    from sqlalchemy import URL

    return URL.create(
        "postgresql+psycopg",
        username=values["POSTGRES_USER"],
        password=values["POSTGRES_PASSWORD"],
        host="127.0.0.1",
        port=18098,
        database="recovery_disposable",
    )


def visible_answer(question):
    """Answer from the visible question only; no rubric is read to construct it."""
    lower = question.lower()
    if any(word in lower for word in ("python", "mutable", "dictionary", "list", "binding")):
        return (
            "A variable binds to an object; mutable lists and dictionaries change in place. "
            "Two aliases observe the same mutation. I avoid a mutable default by using None "
            "and allocating inside the function. A shallow copy keeps nested object references. "
            "I would test two independent calls and nested mutations to detect shared state. "
            "An immutable tuple prevents replacing its elements but can contain a mutable list."
        )
    if any(word in lower for word in ("sql", "index", "query", "join", "database")):
        return (
            "I first inspect EXPLAIN ANALYZE using representative data. A composite index should "
            "match filtering and ordering; a low-selectivity predicate may still favor a scan. "
            "I compare latency and write overhead before and after the index. Transactions "
            "make related writes atomic; a unique request key prevents duplicate effects on retry. "
            "I test concurrent retries, rollbacks and isolation anomalies across multiple runs."
        )
    return (
        "I validate the request shape and resource ownership before writing. "
        "For retries I persist a unique idempotency key and result in one database transaction; "
        "a repeated request returns the original result without another side effect. "
        "Concurrent requests are fenced by a uniqueness constraint. External calls have "
        "bounded timeouts. I test invalid inputs, a foreign owner, simultaneous retries "
        "and rollback after failure. I compare correctness and measured latency under "
        "representative load before changing the design."
    )


def candidate_safe(value):
    forbidden = {
        "mastery",
        "uncertainty",
        "rubric",
        "utility",
        "difficulty",
        "model_id",
        "graph_trace",
        "assessment_objective",
    }
    if isinstance(value, dict):
        if forbidden.intersection(value):
            raise SmokeFailure("hidden_live_fields")
        for item in value.values():
            candidate_safe(item)
    elif isinstance(value, list):
        for item in value:
            candidate_safe(item)


def run(output):
    from cryptography.fernet import Fernet
    from dotenv import dotenv_values
    from sqlalchemy import create_engine, select, text
    from sqlalchemy.schema import CreateSchema

    key = (dotenv_values(ROOT / ".env").get("INTERVIEWFORGE_DEEPSEEK_API_KEY") or "").strip()
    if not key:
        raise SmokeFailure("missing_deepseek_key")
    schema = "deepseek_smoke_" + uuid4().hex[:16]
    url = synthetic_url()
    with create_engine(url).begin() as connection:
        connection.execute(CreateSchema(schema))
    os.environ.update(
        INTERVIEWFORGE_ENVIRONMENT="development",
        INTERVIEWFORGE_ALLOW_PAID_MODELS="true",
        INTERVIEWFORGE_DATABASE_URL=url.render_as_string(hide_password=False),
        INTERVIEWFORGE_FERNET_KEY=Fernet.generate_key().decode(),
        INTERVIEWFORGE_SESSION_SECRET="synthetic-deepseek-only-" + uuid4().hex,
        INTERVIEWFORGE_DEEPSEEK_API_KEY=key,
        INTERVIEWFORGE_DEEPSEEK_BASE_URL="https://api.deepseek.com",
        INTERVIEWFORGE_ENFORCE_INFERENCE_BUDGET="true",
        INTERVIEWFORGE_INFERENCE_BUDGET_REQUESTS="5",
        INTERVIEWFORGE_INFERENCE_BUDGET_TOKENS="6000000",
        INTERVIEWFORGE_INFERENCE_BUDGET_MICRO_USD="2000000",
        INTERVIEWFORGE_INFERENCE_CANDIDATE_REQUESTS="5",
        INTERVIEWFORGE_INFERENCE_CANDIDATE_CONCURRENCY="1",
        INTERVIEWFORGE_INFERENCE_GLOBAL_CONCURRENCY="1",
        INTERVIEWFORGE_INFERENCE_REQUEST_BOUNDS="{}",
        INTERVIEWFORGE_INFERENCE_BUDGET_MODELS=json.dumps(POLICIES),
        INTERVIEWFORGE_ASR_ENGINE="disabled",
        INTERVIEWFORGE_MODEL_TIMEOUT_SECONDS="45",
        LANGSMITH_TRACING="false",
        LANGCHAIN_TRACING_V2="false",
        **{"INTERVIEWFORGE_MODEL_" + role.upper(): model for role, model in MODELS.items()},
    )
    sys.path.insert(0, str(ROOT / "backend"))
    from app.agents import budget
    from app.agents.deepseek import DeepSeekAdapter, InvocationResult
    from app.agents.provider import set_agent_adapter_factory
    from app.agents.telemetry import SmokeBudget, bounded_smoke
    from app.infrastructure.crypto import decrypt_text
    from app.infrastructure.database import Base, SessionLocal
    from app.infrastructure.models import (
        AgentCall,
        AssessmentReport,
        AssessmentSession,
        CompetencyEvidence,
        InferenceBudget,
        InferenceReservation,
        InterviewTurn,
        SessionCompetencyState,
    )
    from app.main import app
    from docx import Document
    from fastapi.testclient import TestClient

    engine = create_engine(
        url,
        connect_args={
            "options": f"-csearch_path={schema} -cstatement_timeout=15000 -clock_timeout=5000"
        },
    )
    with engine.connect() as connection:
        assert connection.scalar(text("SELECT current_schema()")) == schema
    SessionLocal.configure(bind=engine)
    Base.metadata.create_all(engine)
    budget.initialize()
    gate = Gate(httpx.AsyncHTTPTransport(retries=0))
    report = {
        "scope": "one-question synthetic API interview, not a quality study",
        "schema": schema,
        "status": "failed",
        "hosted_attempts": gate.records,
        "source": "https://api-docs.deepseek.com/quick_start/pricing/",
        "policy": POLICIES,
        "ceiling_micro_usd": 2000000,
    }
    scoring_before_report = []

    def calls():
        with SessionLocal() as db:
            return [
                {
                    name: getattr(call, name)
                    for name in (
                        "agent_role",
                        "model_id",
                        "returned_model_id",
                        "outcome",
                        "failure_code",
                        "request_count",
                        "http_status",
                        "schema_valid",
                        "application_accepted",
                        "fallback_used",
                        "prompt_tokens",
                        "completion_tokens",
                    )
                }
                for call in db.scalars(select(AgentCall).order_by(AgentCall.created_at))
            ]

    def audit_calls():
        bad = [
            call
            for call in calls()
            if call["request_count"]
            and (call["application_accepted"] is not True or call["fallback_used"] is not False)
        ]
        if bad:
            gate.stop("application_validation_rejected")

    def scoring():
        with SessionLocal() as db:
            return sorted(
                (row.competency_id, row.mastery, row.uncertainty, row.evidence_count)
                for row in db.scalars(select(SessionCompetencyState))
            )

    class GuardedAdapter(DeepSeekAdapter):
        def invoke(self, role, *args, **kwargs):
            audit_calls()
            try:
                gate.before(role.value)
            except SmokeFailure as error:
                return InvocationResult(None, MODELS[role.value], "fallback", str(error), 0)
            if role.value == "report":
                scoring_before_report.extend(scoring())
            result = super().invoke(role, *args, **kwargs)
            if role.value == "interviewer" and result.payload is not None:
                # This harness contains only synthetic content; capture the proposal
                # before application validation so a rejection can be diagnosed.
                report["synthetic_generated_question"] = result.payload.question
            with SessionLocal() as db:
                rows = list(db.scalars(select(InferenceReservation)))
                if len(rows) != len(gate.records) or any(row.state != "settled" for row in rows):
                    gate.stop("unsettled_provider_liability")
            if result.payload is None or result.returned_model_id != MODELS[role.value]:
                gate.stop("provider_schema_or_model_failure")
            return result

    adapter = GuardedAdapter(gate)
    assert not adapter._unmetered_test
    set_agent_adapter_factory(lambda: adapter)
    logging.getLogger("httpx").setLevel(logging.WARNING)

    def request(client, method, path, **kwargs):
        if gate.failure:
            raise SmokeFailure(gate.failure)
        response = client.request(method, path, **kwargs)
        audit_calls()
        if gate.failure:
            raise SmokeFailure(gate.failure)
        if response.status_code >= 400:
            raise SmokeFailure("synthetic_api_http_failure")
        return response.json()

    try:
        with TestClient(app) as client:
            auth = request(
                client,
                "POST",
                "/api/auth/register",
                json={
                    "email": f"deepseek-{uuid4().hex}@example.com",
                    "password": "synthetic-deepseek-only-password",
                },
            )
            headers = {"Authorization": "Bearer " + auth["access_token"]}
            request(
                client,
                "PUT",
                "/api/consent",
                headers=headers,
                json={"hosted_processing": True, "long_term_memory": False},
            )
            doc = Document()
            doc.add_paragraph("Synthetic candidate. Python, FastAPI, PostgreSQL.")
            doc.add_paragraph("Projects")
            doc.add_paragraph("Atlas | FastAPI, PostgreSQL")
            doc.add_paragraph(
                "Implemented request validation and a transaction with a unique idempotency key."
            )
            stream = io.BytesIO()
            doc.save(stream)
            upload = request(
                client,
                "POST",
                "/api/resumes",
                headers=headers,
                files={
                    "file": (
                        "synthetic.docx",
                        stream.getvalue(),
                        "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
                    )
                },
            )
            gate.deadline = time.monotonic() + 90
            with bounded_smoke(SmokeBudget(5, 90)):
                request(
                    client,
                    "POST",
                    f"/api/resumes/{upload['id']}/confirm",
                    headers=headers,
                    json={"corrected_redacted_text": upload["redacted_text"]},
                )
                session = request(
                    client,
                    "POST",
                    "/api/sessions",
                    headers=headers,
                    json={"resume_id": upload["id"], "role_id": "backend-engineer"},
                )
                sid = session["id"]
                report["session_id"] = sid
                with SessionLocal() as db:
                    db.get(AssessmentSession, sid).question_budget = 1
                    db.commit()
                live = request(client, "POST", f"/api/sessions/{sid}/start", headers=headers)
                candidate_safe(live)
                question = live["turn"]["question"]
                report["synthetic_question"] = question
                answer = visible_answer(question)
                report["synthetic_answer"] = answer
                finished = request(
                    client,
                    "POST",
                    f"/api/sessions/{sid}/answers",
                    headers=headers,
                    json={"answer": answer, "idempotency_key": "single-live-answer"},
                )
                if finished["status"] != "completed":
                    raise SmokeFailure("one_question_stop_failed")
                result = request(client, "GET", f"/api/sessions/{sid}/report", headers=headers)
                if request(client, "GET", f"/api/sessions/{sid}/report", headers=headers) != result:
                    raise SmokeFailure("report_replay_changed")
            if scoring_before_report != scoring():
                raise SmokeFailure("report_mutated_scores")
            with SessionLocal() as db:
                turn = db.scalar(select(InterviewTurn).where(InterviewTurn.session_id == sid))
                report["question_validation"] = turn.generation_validation
                if (
                    turn.question_source != "dynamic"
                    or turn.generation_validation.get("valid") is not True
                ):
                    raise SmokeFailure("generated_question_not_accepted")
                evidence = list(
                    db.scalars(
                        select(CompetencyEvidence).where(
                            CompetencyEvidence.session_id == sid,
                            CompetencyEvidence.criterion_id != "aggregate",
                        )
                    )
                )
                report["evidence"] = [
                    {
                        "criterion_id": row.criterion_id,
                        "start": row.start_offset,
                        "end": row.end_offset,
                        "quote": decrypt_text(row.encrypted_quote),
                    }
                    for row in evidence
                ]
                if not evidence or any(
                    answer[row.start_offset : row.end_offset] != decrypt_text(row.encrypted_quote)
                    for row in evidence
                ):
                    raise SmokeFailure("criterion_evidence_missing_or_not_exact")
                saved = db.scalar(
                    select(AssessmentReport).where(AssessmentReport.session_id == sid)
                )
                if saved.narrative_source != "model":
                    raise SmokeFailure("report_validation_fallback")
            if gate.seen != set(CAPS):
                raise SmokeFailure("not_all_five_roles_exercised")
            report.update(
                status="passed",
                live_candidate_safe=True,
                report_scores_immutable=True,
                exact_criterion_evidence=True,
            )
    except Exception as error:
        report["failure"] = str(error) if isinstance(error, SmokeFailure) else type(error).__name__
        gate.stop(report["failure"])
    finally:
        try:
            adapter.close()
        except Exception as error:
            report["status"] = "failed"
            report["cleanup_failure"] = type(error).__name__
        report["calls"] = calls()
        with SessionLocal() as db:
            ledger = db.get(InferenceBudget, "application")
            report["ledger"] = {
                name: getattr(ledger, name)
                for name in ("requests", "tokens", "micro_usd", "frozen")
            }
            report["reservations"] = [
                {
                    name: getattr(row, name)
                    for name in ("state", "reason", "model_id", "tokens", "micro_usd")
                }
                for row in db.scalars(select(InferenceReservation))
            ]
        report["cost_provenance"] = (
            "conservative peak cache-miss estimate from provider token usage; "
            "unknown liabilities remain reserved; not provider-invoice charge"
        )
        output.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
        engine.dispose()
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--run-live", action="store_true")
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    if not args.run_live or args.output.exists():
        parser.error(
            "Explicit --run-live and a new output path required; "
            "never repeat a failed batch automatically"
        )
    args.output.parent.mkdir(parents=True, exist_ok=True)
    with args.output.open("x", encoding="utf-8") as marker:
        json.dump({"status": "started", "scope": "nonrepeatable bounded live batch"}, marker)
    try:
        report = run(args.output)
    except Exception as error:
        report = {
            "status": "failed",
            "failure": str(error) if isinstance(error, SmokeFailure) else type(error).__name__,
            "phase": "setup_or_unhandled_failure; inspect evidence before another run",
        }
        args.output.write_text(json.dumps(report, indent=2), encoding="utf-8")
    print(
        json.dumps(
            {
                "status": report["status"],
                "failure": report.get("failure"),
                "output": str(args.output),
                "hosted_attempts": len(report.get("hosted_attempts", [])),
            }
        )
    )
    return 0 if report["status"] == "passed" else 1


if __name__ == "__main__":
    raise SystemExit(main())
