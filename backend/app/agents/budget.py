"""Cumulative, fail-closed PostgreSQL admission, independent of observed AgentCall usage."""

import json
import logging
import re
from contextlib import contextmanager
from contextvars import ContextVar
from dataclasses import dataclass
from hashlib import sha256
from typing import Any

from sqlalchemy import func, inspect, select, text
from sqlalchemy.exc import SQLAlchemyError

from app.config import get_settings
from app.infrastructure.database import SessionLocal
from app.infrastructure.leases import worker_lease
from app.infrastructure.models import (
    Consent,
    InferenceBudget,
    InferenceReceipt,
    InferenceReservation,
    InferenceSlotRelease,
    InterviewOperation,
    User,
    now,
)

ACTIVE = ("reserved", "dispatched", "unknown")
MAX_VALUE = 2**60
LIFECYCLE_LOCK = 821021


@contextmanager
def provider_lifecycle_guard():  # type: ignore[no-untyped-def]
    """Maintenance cannot release a slot while a new-code local invocation is alive."""
    with _transaction() as db:
        if not db.scalar(
            text("SELECT pg_try_advisory_xact_lock_shared(:key)"), {"key": LIFECYCLE_LOCK}
        ):
            raise BudgetDenied("budget_maintenance_active")
        yield


class BudgetDenied(Exception):
    pass


@dataclass(frozen=True)
class Identity:
    user_id: str
    work_id: str
    lease: tuple[str, str] | None = None


identity: ContextVar[Identity | None] = ContextVar("inference_identity", default=None)


def policy_hash() -> str:
    settings = get_settings()
    values = {k: v for k, v in settings.model_dump().items() if k.startswith("inference_")}
    if not settings.inference_request_bounds:
        values.pop("inference_request_bounds", None)  # Preserve existing policy hashes.
    values["provider_base_url"] = settings.deepseek_base_url
    values["thinking_roles"] = ["planner"]
    return sha256(json.dumps(values, sort_keys=True).encode()).hexdigest()


def _limits() -> None:
    s = get_settings()
    if (
        s.inference_global_concurrency > 8
        or s.inference_candidate_concurrency > s.inference_global_concurrency
    ):
        raise BudgetDenied("budget_unavailable")
    values = (
        s.inference_budget_requests,
        s.inference_budget_tokens,
        s.inference_candidate_requests,
        s.inference_candidate_concurrency,
        s.inference_global_concurrency,
    )
    if (
        any(not 0 < v < MAX_VALUE for v in values)
        or not 0 <= s.inference_budget_micro_usd < MAX_VALUE
    ):
        raise BudgetDenied("budget_exhausted")


@contextmanager
def _transaction():  # type: ignore[no-untyped-def]
    # Ledger settlement must survive expired application leases. Dispatch checks its
    # captured lease independently; the global ORM commit hook must not fence accounting.
    token = worker_lease.set(None)
    try:
        with SessionLocal() as db:
            if db.get_bind().dialect.name != "postgresql":
                raise BudgetDenied("budget_unavailable")
            yield db
            db.commit()
    except SQLAlchemyError:
        raise BudgetDenied("budget_unavailable") from None
    finally:
        worker_lease.reset(token)


def initialize() -> None:
    """Explicit maintainer initialization only; never called automatically on startup."""
    _limits()
    with _transaction() as db:
        if db.get(InferenceBudget, "application") is not None:
            raise BudgetDenied("budget_already_initialized")
        db.add(InferenceBudget(id="application", policy_hash=policy_hash()))


def _locked(db: Any, *, verify: bool = True) -> InferenceBudget:
    row = db.scalar(
        select(InferenceBudget).where(InferenceBudget.id == "application").with_for_update()
    )
    if row is None or verify and (row.frozen or row.policy_hash != policy_hash()):
        raise BudgetDenied("budget_unavailable")
    return row  # type: ignore[no-any-return]


def _owner(db: Any, who: Identity) -> int:
    consent = db.execute(
        select(Consent.hosted_processing, Consent.revision).where(Consent.user_id == who.user_id)
    ).one_or_none()
    if (
        not db.scalar(select(User.id).where(User.id == who.user_id))
        or not consent
        or not consent[0]
    ):
        raise BudgetDenied("hosted_not_authorized")
    if who.lease is not None:
        op, owner = who.lease
        if not db.scalar(
            select(InterviewOperation.id).where(
                InterviewOperation.id == op,
                InterviewOperation.lease_owner == owner,
                InterviewOperation.active_slot == 1,
                InterviewOperation.lease_expires_at > now(),
            )
        ):
            raise BudgetDenied("hosted_not_authorized")

    return int(consent[1])


def _price(policy: dict[str, int | bool], inputs: int, outputs: int) -> int:
    return (
        inputs * int(policy["input_rate"]) + outputs * int(policy["output_rate"]) + 999999
    ) // 1000000 + int(policy["fee"])


def authorize_hosted_call(who: Identity) -> None:
    """Local unbudgeted calls still require current consent and a valid worker lease."""
    with _transaction() as db:
        _owner(db, who)


def active_condition() -> Any:
    condition: Any = InferenceReservation.state.in_(ACTIVE)
    if getattr(get_settings(), "hosted_slot_recovery_enabled", False):
        condition &= (
            ~select(InferenceSlotRelease.reservation_id)
            .where(InferenceSlotRelease.reservation_id == InferenceReservation.id)
            .exists()
        )
    return condition


def request_input_cap(model: str, role: str, request_bytes: int) -> int | None:
    """Only certified exact-model bounds may reduce a reservation. No token guessing."""
    limits = {
        "profile": 32000,
        "planner": 24000,
        "interviewer": 16000,
        "evaluator": 32000,
        "report": 32000,
    }
    if request_bytes > limits[role]:
        raise BudgetDenied("budget_context_limit")
    bound = get_settings().inference_request_bounds.get(f"{model}:{role}")
    if bound is None:
        return None
    fields = ("input_cap", "tokens_per_byte", "framing_tokens")
    if (
        bound.get("certified") is not True
        or any(type(bound.get(k)) is not int or not 0 <= int(bound[k]) < MAX_VALUE for k in fields)
        or int(bound["tokens_per_byte"]) < 1
        or int(bound["input_cap"]) < 1
    ):
        raise BudgetDenied("budget_policy_unverified")
    if request_bytes * int(bound["tokens_per_byte"]) + int(bound["framing_tokens"]) > int(
        bound["input_cap"]
    ):
        raise BudgetDenied("budget_context_limit")
    return int(bound["input_cap"])


def reserve(
    who: Identity, key: str, model: str, output_cap: int, input_cap: int | None = None
) -> str:
    _limits()
    s = get_settings()
    p = s.inference_budget_models.get(model, {})
    fields = ("input_cap", "output_cap", "input_rate", "output_rate", "fee")
    if (
        p.get("certified") is not True
        or any(type(p.get(n)) is not int or not 0 <= int(p[n]) <= 10**12 for n in fields)
        or not 0 < output_cap <= int(p.get("output_cap", 0))
        or not int(p["input_cap"]) > 0
    ):
        raise BudgetDenied("budget_policy_unverified")
    if input_cap is not None and not 0 < input_cap <= int(p["input_cap"]):
        raise BudgetDenied("budget_policy_unverified")
    effective_input = int(p["input_cap"]) if input_cap is None else input_cap
    tokens = effective_input + output_cap
    amount = _price(p, effective_input, output_cap)
    with _transaction() as db:
        budget = _locked(db)
        consent_revision = _owner(db, who)
        if db.scalar(
            select(InferenceReservation.id).where(InferenceReservation.attempt_key == key)
        ):
            raise BudgetDenied("budget_duplicate")
        candidate = (
            select(func.count())
            .select_from(InferenceReservation)
            .where(
                InferenceReservation.budget_id == budget.id,
                InferenceReservation.user_id == who.user_id,
            )
        )
        if (db.scalar(candidate) or 0) >= s.inference_candidate_requests:
            raise BudgetDenied("candidate_limit")
        active = (
            select(func.count())
            .select_from(InferenceReservation)
            .where(InferenceReservation.budget_id == budget.id, active_condition())
        )
        if (db.scalar(active) or 0) >= s.inference_global_concurrency or (
            db.scalar(active.where(InferenceReservation.user_id == who.user_id)) or 0
        ) >= s.inference_candidate_concurrency:
            raise BudgetDenied("candidate_limit")
        if (
            budget.requests + 1 > s.inference_budget_requests
            or budget.tokens + tokens > s.inference_budget_tokens
            or budget.micro_usd + amount > s.inference_budget_micro_usd
        ):
            raise BudgetDenied("budget_exhausted")
        budget.requests += 1
        budget.tokens += tokens
        budget.micro_usd += amount
        row = InferenceReservation(
            budget_id=budget.id,
            user_id=who.user_id,
            attempt_key=key,
            model_id=model,
            policy={
                **p,
                "input_cap": effective_input,
                "output_cap": output_cap,
                "consent_revision": consent_revision,
            },
            tokens=tokens,
            micro_usd=amount,
        )
        db.add(row)
        db.flush()
        result = row.id
    return result


def dispatch(reservation: str, who: Identity) -> None:
    with _transaction() as db:
        _locked(db)
        consent_revision = _owner(db, who)
        row = db.get(InferenceReservation, reservation)
        if row is None or row.user_id != who.user_id or row.state != "reserved":
            raise BudgetDenied("budget_duplicate")
        if row.policy["consent_revision"] != consent_revision:
            raise BudgetDenied("hosted_not_authorized")
        row.state = "dispatched"
        if inspect(db.connection()).has_table("inference_receipts"):
            db.add(InferenceReceipt(reservation_id=reservation))


def finalize(
    reservation: str,
    inputs: int | None,
    outputs: int | None,
    returned_model: str | None,
    reported_micro_usd: int | None = None,
    receipt: dict[str, object] | None = None,
) -> str | None:
    with _transaction() as db:
        budget = _locked(db, verify=False)
        row = db.get(InferenceReservation, reservation)
        if row is not None and inspect(db.connection()).has_table("inference_receipts"):
            saved = db.get(InferenceReceipt, reservation)
            if saved is not None:
                saved.finished_at = saved.finished_at or now()
                for key, value in (
                    ("inputs", inputs),
                    ("outputs", outputs),
                    ("reported_micro_usd", reported_micro_usd),
                ):
                    if (
                        getattr(saved, key) is None
                        and type(value) is int
                        and 0 <= value < MAX_VALUE
                    ):
                        setattr(saved, key, value)
                for key in ("generation_id", "request_id"):
                    identifier = (receipt or {}).get(key)
                    if (
                        getattr(saved, key) is None
                        and isinstance(identifier, str)
                        and re.fullmatch(r"[A-Za-z0-9_.:-]{1,255}", identifier)
                    ):
                        setattr(saved, key, identifier)
                status = (receipt or {}).get("http_status")
                if saved.http_status is None and type(status) is int and 100 <= status <= 599:
                    saved.http_status = status
        if row is not None and row.state == "reserved":
            budget.tokens -= row.tokens
            budget.micro_usd -= row.micro_usd
            row.state, row.reason = "cancelled", "never_dispatched"

            return None
        if row is None or row.state not in {"dispatched", "unknown"}:
            return None
        row.state, row.reason = "unknown", "usage_unknown"
        known = all(type(v) is int and 0 <= v < MAX_VALUE for v in (inputs, outputs))
        actual_tokens = (
            inputs + outputs if known and inputs is not None and outputs is not None else row.tokens
        )
        actual_money = max(
            _price(row.policy, inputs, outputs)
            if known and inputs is not None and outputs is not None
            else row.micro_usd,
            reported_micro_usd or 0,
        )
        if actual_money >= MAX_VALUE:
            budget.frozen, row.reason = True, "usage_unrepresentable"
            return "budget_usage_bound_exceeded"
        mismatch = returned_model != row.model_id and (returned_model is not None or known)
        exceeded = actual_money > row.micro_usd or (
            known
            and inputs is not None
            and outputs is not None
            and (inputs > int(row.policy["input_cap"]) or outputs > int(row.policy["output_cap"]))
        )
        if mismatch or exceeded:
            budget.frozen = True
            row.reason = "model_mismatch" if mismatch else "usage_bound_exceeded"
            token_debt, money_debt = (
                max(0, actual_tokens - row.tokens),
                max(0, actual_money - row.micro_usd),
            )
            budget.tokens += token_debt
            budget.micro_usd += money_debt
            row.tokens += token_debt
            row.micro_usd += money_debt
            return "budget_model_mismatch" if mismatch else "budget_usage_bound_exceeded"
        if known and returned_model == row.model_id:
            budget.tokens -= row.tokens - actual_tokens
            budget.micro_usd -= row.micro_usd - actual_money
            row.tokens, row.micro_usd, row.state, row.reason = (
                actual_tokens,
                actual_money,
                "settled",
                None,
            )
    return None


def recover() -> None:
    """Recover only with no live local invocations across cooperating workers."""
    with _transaction() as db:
        if not db.scalar(text("SELECT pg_try_advisory_xact_lock(:key)"), {"key": LIFECYCLE_LOCK}):
            return
        budget = _locked(db, verify=False)
        for row in db.scalars(
            select(InferenceReservation).where(
                InferenceReservation.state.in_(("reserved", "dispatched"))
            )
        ):
            if row.state == "reserved":
                budget.tokens -= row.tokens
                budget.micro_usd -= row.micro_usd
                row.state, row.reason = "cancelled", "never_dispatched"
            else:
                row.state, row.reason = "unknown", "restart_unknown"
        db.flush()
        unknown = (
            db.scalar(
                select(func.count())
                .select_from(InferenceReservation)
                .where(InferenceReservation.state == "unknown")
            )
            or 0
        )
        if unknown:
            occupied = (
                db.scalar(
                    select(func.count()).select_from(InferenceReservation).where(active_condition())
                )
                or 0
            )
            logging.getLogger("uvicorn.error").warning(
                json.dumps(
                    {
                        "event": "inference_recovery",
                        "unknown_liabilities": unknown,
                        "available_local_slots": max(
                            0, get_settings().inference_global_concurrency - occupied
                        ),
                        "action": "run_inference_status_and_review_offline_reconciliation",
                    }
                )
            )


def cancel_before_send(reservation: str) -> None:
    """Internal transport proof only: POST was never entered, even if dispatch committed."""
    with _transaction() as db:
        ledger = _locked(db, verify=False)
        row = db.get(InferenceReservation, reservation)
        if row is not None and row.state in {"reserved", "dispatched"}:
            ledger.tokens -= row.tokens
            ledger.micro_usd -= row.micro_usd
            row.state, row.reason = "cancelled", "never_dispatched"
            if inspect(db.connection()).has_table("inference_receipts"):
                saved = db.get(InferenceReceipt, reservation)
                if saved is not None:
                    saved.finished_at = saved.finished_at or now()


def attempt_key(work_id: str, role: str, invocation: int, ordinal: int) -> str:
    return sha256(f"{work_id}:{role}:{invocation}:{ordinal}".encode()).hexdigest()


def readiness() -> bool:
    try:
        _limits()
        with SessionLocal() as db:
            if db.get_bind().dialect.name != "postgresql":
                return False
            row = db.get(InferenceBudget, "application")
            s = get_settings()
            active = (
                db.scalar(
                    select(func.count()).select_from(InferenceReservation).where(active_condition())
                )
                or 0
            )
            return bool(
                row is not None
                and not row.frozen
                and row.policy_hash == policy_hash()
                and row.requests < s.inference_budget_requests
                and row.tokens < s.inference_budget_tokens
                and row.micro_usd <= s.inference_budget_micro_usd
                and active < s.inference_global_concurrency
            )
    except (SQLAlchemyError, BudgetDenied):
        return False
