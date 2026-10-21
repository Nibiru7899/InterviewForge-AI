import asyncio
import json
import logging
import re
import threading
import time
from collections.abc import Iterator
from concurrent.futures import CancelledError as FutureCancelledError
from contextlib import contextmanager
from contextvars import ContextVar
from dataclasses import dataclass, replace
from decimal import ROUND_CEILING, Decimal, InvalidOperation, localcontext
from enum import StrEnum
from hashlib import sha256
from typing import Any, Protocol, cast

import httpx
from pydantic import BaseModel, ValidationError

from app.agents import budget as durable_budget
from app.agents.telemetry import Attempt, AttemptJournal, journal, smoke_budget
from app.config import get_settings


async def _finish_ledger_call(function: Any, *args: Any) -> tuple[Any, bool]:
    """Cancellation cannot abandon a database thread that may still commit."""
    task = asyncio.create_task(asyncio.to_thread(function, *args))
    cancelled = False
    while True:
        try:
            return await asyncio.shield(task), cancelled
        except asyncio.CancelledError:
            cancelled = True
            if task.done():
                return task.result(), cancelled


class AgentRole(StrEnum):
    PROFILE = "profile"
    PLANNER = "planner"
    INTERVIEWER = "interviewer"
    EVALUATOR = "evaluator"
    REPORT = "report"


@dataclass(frozen=True)
class InvocationResult:
    payload: BaseModel | None
    model_id: str
    outcome: str
    failure_code: str | None
    latency_ms: int | None
    request_count: int = 0
    prompt_tokens: int | None = None
    completion_tokens: int | None = None
    returned_model_id: str | None = None
    http_status: int | None = None
    prompt_version: str | None = None
    prompt_characters: int | None = None
    request_bytes: int | None = None
    attempts: tuple[Attempt, ...] = ()
    prompt_cache_hit_tokens: int | None = None
    prompt_cache_miss_tokens: int | None = None


_operation_deadline: ContextVar[float | None] = ContextVar("agent_deadline", default=None)


@contextmanager
def shared_deadline(seconds: float) -> Iterator[None]:
    outer = _operation_deadline.get()
    deadline = time.monotonic() + seconds
    token = _operation_deadline.set(min(outer, deadline) if outer is not None else deadline)
    try:
        yield
    finally:
        _operation_deadline.reset(token)


def deadline_seconds(role: AgentRole) -> float:
    normal = {AgentRole.EVALUATOR: 15.0, AgentRole.REPORT: 30.0}.get(role, 10.0)
    normal = max(normal, min(get_settings().model_timeout_seconds, 60.0))
    deadline = _operation_deadline.get()
    return min(normal, max(0.0, deadline - time.monotonic())) if deadline is not None else normal


class AgentAdapter(Protocol):
    def invoke(
        self,
        role: AgentRole,
        system_prompt: str,
        user_prompt: str,
        output_type: type[BaseModel],
        strict_schema: bool,
    ) -> InvocationResult: ...


CAPABILITIES = {
    AgentRole.PROFILE: {"format": "json", "repair": False},
    AgentRole.PLANNER: {"format": "json", "repair": False},
    AgentRole.INTERVIEWER: {"format": "json", "repair": False},
    AgentRole.EVALUATOR: {"format": "json", "repair": False},
    AgentRole.REPORT: {"format": "json", "repair": False},
}


def model_readiness() -> dict[str, object]:
    settings = get_settings()
    admitted = (
        bool(settings.deepseek_api_key)
        and settings.allow_paid_models
        and (not settings.enforce_inference_budget or durable_budget.readiness())
    )
    return {
        "configured": bool(settings.deepseek_api_key),
        "budget_admission": (
            "disabled_for_local_testing"
            if not settings.enforce_inference_budget
            else "available"
            if admitted
            else "blocked"
        ),
        "agents": {
            role.value: {
                "ready": (
                    admitted
                    and (
                        not settings.enforce_inference_budget
                        or settings.inference_budget_models.get(configured_model(role), {}).get(
                            "certified"
                        )
                        is True
                    )
                ),
                "availability": "unverified",
                **CAPABILITIES[role],
            }
            for role in AgentRole
        },
    }


def configured_model(role: AgentRole) -> str:
    settings = get_settings()
    return {
        AgentRole.PROFILE: settings.model_profile,
        AgentRole.PLANNER: settings.model_planner,
        AgentRole.INTERVIEWER: settings.model_interviewer,
        AgentRole.EVALUATOR: settings.model_evaluator,
        AgentRole.REPORT: settings.model_report,
    }[role]


class DeepSeekAdapter:
    def __init__(
        self,
        transport: httpx.AsyncBaseTransport | None = None,
    ) -> None:
        self.provider = "deepseek"
        # Only explicit test doubles skip ownership. Real local testing may disable
        # cumulative budgets, while retaining consent and worker-lease validation.
        self._unmetered_test = isinstance(transport, httpx.MockTransport) and (
            get_settings().environment == "test"
        )
        self._loop = asyncio.new_event_loop()
        self._thread = threading.Thread(target=self._loop.run_forever, daemon=True)
        self._thread.start()
        self._client = httpx.AsyncClient(
            transport=transport, limits=httpx.Limits(max_connections=8, max_keepalive_connections=8)
        )
        self._suppressed: dict[str, float] = {}
        self._invocations: set[asyncio.Task[InvocationResult]] = set()

    def _configuration(self, role: AgentRole) -> tuple[str, str, str | None]:
        settings = get_settings()
        return configured_model(role), settings.deepseek_base_url, settings.deepseek_api_key

    def close(self) -> None:
        async def shutdown() -> None:
            # The graph can return before a timed-out invocation finishes settlement.
            # Keep the event loop alive until those ledger/journal finalizers complete.
            if self._invocations:
                await asyncio.gather(*tuple(self._invocations), return_exceptions=True)
            await self._client.aclose()

        asyncio.run_coroutine_threadsafe(shutdown(), self._loop).result(timeout=5)
        self._loop.call_soon_threadsafe(self._loop.stop)
        self._thread.join(timeout=5)

    def invoke(
        self,
        role: AgentRole,
        system_prompt: str,
        user_prompt: str,
        output_type: type[BaseModel],
        strict_schema: bool,
    ) -> InvocationResult:
        settings = get_settings()
        invoke_started = time.perf_counter()
        model_id, base_url, api_key = self._configuration(role)
        if deadline_seconds(role) <= 0:
            return InvocationResult(None, model_id, "fallback", "timeout", 0)
        budget = smoke_budget.get()
        if budget is not None and base_url.rstrip("/") != "https://api.deepseek.com":
            return InvocationResult(None, model_id, "fallback", "unsafe_smoke_configuration", 0)
        route_key = sha256(f"{model_id}:{base_url}:{api_key}".encode()).hexdigest()
        if self._suppressed.get(route_key, 0) > time.monotonic():
            return InvocationResult(
                None, model_id, "fallback", "provider_temporarily_suppressed", 0
            )
        if not api_key or not api_key.strip():
            return InvocationResult(None, model_id, "fallback", "missing_api_key", None)
        if not settings.allow_paid_models:
            return InvocationResult(None, model_id, "fallback", "paid_models_not_authorized", 0)
        active_journal = journal.get() or AttemptJournal()
        token = journal.set(active_journal)
        cleanup_done = threading.Event()

        async def guarded_invoke() -> InvocationResult:
            task = asyncio.current_task()
            assert task is not None
            self._invocations.add(task)
            try:
                if self._unmetered_test:
                    return await self._invoke(
                        role, system_prompt, user_prompt, output_type, strict_schema
                    )
                with durable_budget.provider_lifecycle_guard():
                    return await self._invoke(
                        role, system_prompt, user_prompt, output_type, strict_schema
                    )
            except durable_budget.BudgetDenied as error:
                return InvocationResult(None, model_id, "fallback", str(error), 0)
            finally:
                self._invocations.discard(task)
                cleanup_done.set()

        try:
            future = asyncio.run_coroutine_threadsafe(
                guarded_invoke(),
                self._loop,
            )
            try:
                result = future.result(timeout=deadline_seconds(role) + 0.05)
            except (TimeoutError, FutureCancelledError) as error:
                future.cancel()
                # A cancelled Future may complete before its coroutine's settlement/journal.
                cleanup_done.wait(timeout=2.0)
                result = InvocationResult(
                    None,
                    model_id,
                    "fallback",
                    "timeout" if isinstance(error, TimeoutError) else "cancelled",
                    None,
                )
            attempts = active_journal.snapshot()
            if result.failure_code:
                who = durable_budget.identity.get()
                correlation = sha256(
                    (who.work_id if who else str(invoke_started)).encode()
                ).hexdigest()
                logging.getLogger("uvicorn.error").warning(
                    json.dumps(
                        {
                            "event": "inference_fallback",
                            "entry_point": "agent_adapter",
                            "provider": self.provider,
                            "correlation_id": correlation,
                            "agent": role.value,
                            "failure": result.failure_code,
                            "http_attempts": len(attempts),
                            "finish_reason": attempts[-1].finish_reason if attempts else None,
                            "completion_tokens": attempts[-1].completion_tokens
                            if attempts
                            else None,
                            "reasoning_tokens": attempts[-1].reasoning_tokens if attempts else None,
                            "duration_ms": round((time.perf_counter() - invoke_started) * 1000, 3),
                            "action": "inspect_inference_status"
                            if result.failure_code.startswith(("budget_", "candidate_limit"))
                            else "inspect_provider_receipt",
                        }
                    )
                )
            return replace(
                result,
                attempts=attempts,
                request_count=len(attempts),
                prompt_characters=attempts[0].prompt_characters if attempts else None,
                request_bytes=attempts[0].request_bytes if attempts else None,
                prompt_cache_hit_tokens=attempts[0].prompt_cache_hit_tokens if attempts else None,
                prompt_cache_miss_tokens=attempts[0].prompt_cache_miss_tokens if attempts else None,
            )
        finally:
            journal.reset(token)

    async def _invoke(
        self,
        role: AgentRole,
        system_prompt: str,
        user_prompt: str,
        output_type: type[BaseModel],
        strict_schema: bool,
    ) -> InvocationResult:
        settings = get_settings()
        model_id, base_url, api_key = self._configuration(role)
        route_key = sha256(f"{model_id}:{base_url}:{api_key}".encode()).hexdigest()
        # Thinking tokens share the output allowance. The Evaluator's long structured
        # JSON was cut off at its cap while thinking, so only the Planner thinks.
        thinking = role is AgentRole.PLANNER
        schema = output_type.model_json_schema()
        question_schema = schema.get("properties", {}).get("question")
        if role is AgentRole.INTERVIEWER and isinstance(question_schema, dict):
            # Guide generation with the existing application bounds; acceptance
            # still requires the application's grounding/objective/novelty checks.
            question_schema.update(minLength=20, maxLength=600, pattern=r"^[^?]*\?[^?]*$")
        # Stable instructions/schema precede candidate data so repeated prefixes can
        # use DeepSeek's automatic, best-effort provider cache. Never cache responses.
        system_prompt += " Return only one JSON object matching this output schema: " + json.dumps(
            schema, sort_keys=True, separators=(",", ":")
        )
        body: dict[str, object] = {
            "model": model_id,
            "messages": [
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_prompt},
            ],
            "thinking": {"type": "enabled" if thinking else "disabled"},
            "stream": False,
            "max_tokens": {
                AgentRole.PROFILE: 2500,
                AgentRole.PLANNER: 2000,
                AgentRole.INTERVIEWER: 300,
                AgentRole.EVALUATOR: 3600,
                AgentRole.REPORT: 1600,
            }[role],
            # DeepSeek JSON mode does not certify schema conformance. Pydantic and
            # the existing application evidence validators remain authoritative.
            "response_format": {"type": "json_object"},
        }
        if thinking:
            body["reasoning_effort"] = "low"
        else:
            body["temperature"] = 0.25 if role is AgentRole.INTERVIEWER else 0.1
        started = time.perf_counter()

        def parse_content(content: str) -> BaseModel:
            if not isinstance(content, str):
                raise ValueError("Missing text content")
            try:
                return output_type.model_validate_json(content)
            except ValidationError:
                if role is AgentRole.INTERVIEWER:
                    raise
                repaired = _extract_json_object(content)
                if repaired is None:
                    raise
                return output_type.model_validate(repaired)

        requests = 0
        prompt_tokens: int | None = None
        completion_tokens: int | None = None
        returned_model_id: str | None = None
        http_status: int | None = None
        try:
            # This timeout includes transport, validation and ledger settlement.
            budget = smoke_budget.get()
            timeout = deadline_seconds(role)
            if budget is not None:
                timeout = min(timeout, max(0.0, budget.deadline - time.monotonic()))
            async with asyncio.timeout(timeout):
                attempts_allowed = 1  # Paid calls are never automatically retried or repaired.
                active_journal = journal.get()
                assert active_journal is not None
                for attempt in range(attempts_allowed):
                    if deadline_seconds(role) <= 0:
                        return InvocationResult(None, model_id, "fallback", "timeout", 0)
                    if budget is not None and not budget.claim():
                        return InvocationResult(
                            None, model_id, "fallback", "smoke_budget_exhausted", 0
                        )
                    request_size = len(
                        json.dumps(body, ensure_ascii=False, separators=(",", ":")).encode()
                    )
                    messages = body["messages"]
                    assert isinstance(messages, list)
                    characters = sum(len(item["content"]) for item in messages)
                    reservation = None
                    if not self._unmetered_test:
                        who = durable_budget.identity.get()
                        if who is None:
                            raise durable_budget.BudgetDenied("budget_unavailable")
                        if request_size > 65536 or any(len(m["content"]) > 32000 for m in messages):
                            raise durable_budget.BudgetDenied("budget_context_limit")
                        if settings.enforce_inference_budget:
                            input_cap = durable_budget.request_input_cap(
                                model_id, role.value, request_size
                            )
                            key = durable_budget.attempt_key(who.work_id, role.value, 0, attempt)
                            reservation, cancelled = await _finish_ledger_call(
                                durable_budget.reserve,
                                who,
                                key,
                                model_id,
                                cast(int, body["max_tokens"]),
                                input_cap,
                            )
                            if cancelled:
                                await _finish_ledger_call(
                                    durable_budget.cancel_before_send, reservation
                                )
                                raise asyncio.CancelledError
                    ordinal = None
                    attempt_started = time.perf_counter()
                    status = None
                    fields: dict[str, object] = {}
                    reported_cost = None
                    receipt: dict[str, object] = {}
                    attempt_outcome = "transport_error"
                    request_started = False
                    try:
                        if reservation is not None:
                            assert who is not None
                            _, cancelled = await _finish_ledger_call(
                                durable_budget.dispatch, reservation, who
                            )
                            if cancelled:
                                raise asyncio.CancelledError
                        elif not self._unmetered_test:
                            assert who is not None
                            _, cancelled = await _finish_ledger_call(
                                durable_budget.authorize_hosted_call, who
                            )
                            if cancelled:
                                raise asyncio.CancelledError
                        ordinal = active_journal.start(request_size, characters)
                        requests += 1
                        timeout = min(settings.model_timeout_seconds, deadline_seconds(role))
                        if budget is not None:
                            timeout = min(timeout, max(0.001, budget.deadline - time.monotonic()))
                        request_started = True
                        response = await self._client.post(
                            f"{base_url.rstrip('/')}/chat/completions",
                            headers={"Authorization": f"Bearer {api_key}"},
                            json=body,
                            timeout=timeout,
                        )
                        status = http_status = response.status_code
                        receipt["provider"] = "deepseek"
                        receipt["http_status"] = status
                        receipt["request_id"] = response.headers.get("x-request-id")
                        attempt_outcome = "http_error"
                        if status == 429 and budget is not None:
                            budget.stop_rate_limited()
                        response.raise_for_status()
                        attempt_outcome = "invalid_output"
                        data = response.json(parse_float=Decimal)
                        if not isinstance(data, dict):
                            raise ValueError("Invalid response envelope")
                        receipt["generation_id"] = data.get("id")
                        returned = data.get("model")
                        if isinstance(returned, str) and len(returned) <= 255:
                            returned_model_id = returned
                            fields["returned_model_id"] = returned
                        usage = data.get("usage", {})
                        if not isinstance(usage, dict):
                            usage = {}
                        if "cost" in usage:
                            try:
                                cost = Decimal(str(usage["cost"]))
                                if (
                                    not cost.is_finite()
                                    or cost < 0
                                    or cost > durable_budget.MAX_VALUE
                                ):
                                    raise InvalidOperation
                                if len(cost.as_tuple().digits) > 128:
                                    raise InvalidOperation
                                if cost == 0:
                                    reported_cost = 0
                                elif cost < Decimal("0.000001"):
                                    reported_cost = 1
                                else:
                                    with localcontext() as precision:
                                        precision.prec = max(28, len(cost.as_tuple().digits) + 8)
                                        reported_cost = int(
                                            (cost * 1000000).to_integral_value(
                                                rounding=ROUND_CEILING
                                            )
                                        )
                            except (InvalidOperation, ValueError):
                                reported_cost = (
                                    durable_budget.MAX_VALUE
                                )  # Unknown/unrepresentable liability.
                        for field in ("prompt_tokens", "completion_tokens"):
                            value = usage.get(field)
                            if (
                                isinstance(value, int)
                                and not isinstance(value, bool)
                                and value >= 0
                            ):
                                fields[field] = value
                                if field == "prompt_tokens":
                                    prompt_tokens = (prompt_tokens or 0) + value
                                else:
                                    completion_tokens = (completion_tokens or 0) + value
                        for field in ("prompt_cache_hit_tokens", "prompt_cache_miss_tokens"):
                            value = usage.get(field)
                            if (
                                isinstance(value, int)
                                and not isinstance(value, bool)
                                and value >= 0
                            ):
                                fields[field] = value
                                receipt[field] = value
                        details = usage.get("completion_tokens_details")
                        reasoning = (
                            details.get("reasoning_tokens") if isinstance(details, dict) else None
                        )
                        if (
                            isinstance(reasoning, int)
                            and not isinstance(reasoning, bool)
                            and reasoning >= 0
                        ):
                            fields["reasoning_tokens"] = reasoning
                        finish_reason = data["choices"][0].get("finish_reason")
                        if isinstance(finish_reason, str) and re.fullmatch(
                            r"[a-z_]{1,32}", finish_reason
                        ):
                            fields["finish_reason"] = finish_reason
                        attempt_outcome = "invalid_output"
                        fields["schema_valid"] = False
                        if finish_reason not in {None, "stop"}:
                            raise ValueError("Incomplete completion")
                        try:
                            payload = parse_content(data["choices"][0]["message"]["content"])
                            fields["schema_valid"] = True
                            attempt_outcome = "success"
                            break
                        except (ValidationError, ValueError, TypeError):
                            raise
                    except (httpx.TimeoutException, TimeoutError, asyncio.CancelledError):
                        attempt_outcome = "timeout"
                        raise
                    finally:
                        settlement_error = None
                        try:
                            if reservation is not None:
                                if not request_started:
                                    await _finish_ledger_call(
                                        durable_budget.cancel_before_send, reservation
                                    )
                                else:
                                    settlement_error, cleanup_cancelled = await _finish_ledger_call(
                                        durable_budget.finalize,
                                        reservation,
                                        cast(int | None, fields.get("prompt_tokens")),
                                        cast(int | None, fields.get("completion_tokens")),
                                        cast(str | None, fields.get("returned_model_id")),
                                        reported_cost,
                                        receipt,
                                    )
                                    if cleanup_cancelled:
                                        raise asyncio.CancelledError
                        finally:
                            if ordinal is not None:
                                active_journal.finish(
                                    ordinal,
                                    outcome=attempt_outcome,
                                    http_status=status,
                                    latency_ms=int((time.perf_counter() - attempt_started) * 1000),
                                    **fields,
                                )
                        if settlement_error is not None:
                            raise durable_budget.BudgetDenied(settlement_error)
            return InvocationResult(
                payload,
                model_id,
                "success",
                None,
                int((time.perf_counter() - started) * 1000),
                requests,
                prompt_tokens,
                completion_tokens,
                returned_model_id,
                http_status,
            )
        except durable_budget.BudgetDenied as error:
            failure_code = str(error)
        except (httpx.TimeoutException, TimeoutError):
            failure_code = "timeout"
        except httpx.HTTPStatusError as error:
            failure_code = (
                "rate_limited"
                if error.response.status_code == 429
                else "model_unavailable"
                if error.response.status_code in {404, 410, 502, 503}
                else "provider_rejected"
            )
        except (httpx.HTTPError, IndexError, KeyError, TypeError, ValueError, ValidationError):
            failure_code = "invalid_output"
        if http_status in {429, 500, 502, 503, 504}:
            self._suppressed[route_key] = time.monotonic() + 30
        return InvocationResult(
            None,
            model_id,
            "fallback",
            failure_code,
            int((time.perf_counter() - started) * 1000),
            requests,
            prompt_tokens,
            completion_tokens,
            returned_model_id,
            http_status,
        )


def parse_non_strict_json(content: str, output_type: type[BaseModel]) -> BaseModel | None:
    try:
        return output_type.model_validate(json.loads(content))
    except (ValidationError, ValueError, TypeError):
        return None


def _extract_json_object(content: str) -> dict[str, object] | None:
    start = content.find("{")
    end = content.rfind("}")
    if start < 0 or end <= start:
        return None
    try:
        value = json.loads(content[start : end + 1])
    except json.JSONDecodeError:
        return None
    return value if isinstance(value, dict) else None
