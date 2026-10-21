"""Offline maintenance only. Unknown liabilities are never refunded or settled here."""

import json
import re
from datetime import UTC, datetime, timedelta
from hashlib import sha256

from sqlalchemy import func, select, text

from app.agents import budget
from app.config import get_settings
from app.infrastructure.models import (
    InferenceReservation,
    InferenceSlotRelease,
    InterviewOperation,
    now,
)

POLICY = "offline-quarantine.v1"


def preview(
    rows: list[dict[str, object]],
    *,
    at: datetime,
    quarantine_seconds: int = 900,
    released_ids: set[str] | None = None,
) -> dict[str, object]:
    if not 900 <= quarantine_seconds <= 604800:
        raise ValueError("Quarantine must be between 15 minutes and seven days")
    items = []
    for row in rows:
        created = datetime.fromisoformat(str(row["created_at"]))
        created = created.replace(tzinfo=UTC) if created.tzinfo is None else created
        # Include two minutes for the original local deadline/cleanup, not just dispatch age.
        eligible_after = created + timedelta(seconds=quarantine_seconds + 120)
        eligible = row["state"] == "unknown" and at >= eligible_after
        already_released = str(row["id"]) in (released_ids or set())
        items.append(
            {
                **row,
                "eligible_after": eligible_after.isoformat(),
                "age_eligible": eligible,
                "after_state": row["state"],
                "slot_before": "released" if already_released else "held",
                "after_slot": "released" if eligible or already_released else "held",
                "new_audit_row": eligible and not already_released,
                "release_reason": "offline_quarantine_liability_retained",
            }
        )
    fingerprint = sha256(json.dumps(rows, sort_keys=True, default=str).encode()).hexdigest()
    return {
        "policy": POLICY,
        "fingerprint": fingerprint,
        "reservations": items,
        "requires": "API stopped for full quarantine; exclusive lifecycle lock; "
        "no active operations; approval",
        "counter_delta": {"requests": 0, "tokens": 0, "micro_usd": 0},
    }


def release_slots(
    ids: list[str],
    *,
    expected_fingerprint: str,
    operator_reference: str,
    api_stopped_acknowledged: bool,
    offline_since: datetime | None = None,
) -> int:
    s = get_settings()
    if not s.hosted_slot_recovery_enabled or not api_stopped_acknowledged:
        raise budget.BudgetDenied("recovery_offline_approval_required")
    if (
        offline_since is None
        or offline_since.tzinfo is None
        or now() < (offline_since + timedelta(seconds=s.hosted_quarantine_seconds))
    ):
        raise budget.BudgetDenied("recovery_offline_quarantine_not_elapsed")
    if not re.fullmatch(r"[A-Za-z0-9_.:-]{1,128}", operator_reference):
        raise ValueError("Use an approval reference, never candidate content")
    if not ids or len(ids) != len(set(ids)):
        raise ValueError("Specify distinct reservation IDs")
    with budget._transaction() as db:
        if not db.scalar(
            text("SELECT pg_try_advisory_xact_lock(:key)"), {"key": budget.LIFECYCLE_LOCK}
        ):
            raise budget.BudgetDenied("recovery_local_request_running")
        budget._locked(db)
        if db.scalar(
            select(func.count())
            .select_from(InterviewOperation)
            .where(InterviewOperation.active_slot == 1)
        ) or db.scalar(
            select(func.count())
            .select_from(InferenceReservation)
            .where(InferenceReservation.state.in_(("reserved", "dispatched")))
        ):
            raise budget.BudgetDenied("recovery_local_work_present")
        rows = list(
            db.scalars(
                select(InferenceReservation)
                .where(InferenceReservation.id.in_(ids))
                .order_by(InferenceReservation.id)
            )
        )
        if len(rows) != len(ids):
            raise ValueError("Reservation missing")
        plan = preview(
            [snapshot(r) for r in rows], at=now(), quarantine_seconds=s.hosted_quarantine_seconds
        )
        if plan["fingerprint"] != expected_fingerprint:
            raise budget.BudgetDenied("recovery_preview_changed")
        existing = set(db.scalars(select(InferenceSlotRelease.reservation_id)))
        unresolved = (
            db.scalar(
                select(func.count())
                .select_from(InferenceSlotRelease)
                .join(
                    InferenceReservation,
                    InferenceReservation.id == InferenceSlotRelease.reservation_id,
                )
                .where(InferenceReservation.state == "unknown")
            )
            or 0
        )
        pending = [r for r in rows if r.id not in existing]
        if unresolved + len(pending) > s.hosted_unknown_release_limit:
            raise budget.BudgetDenied("recovery_unknown_release_limit")
        for r in pending:
            created = (
                r.created_at.replace(tzinfo=UTC) if r.created_at.tzinfo is None else r.created_at
            )
            if (
                r.state != "unknown"
                or now() < created + timedelta(seconds=s.hosted_quarantine_seconds + 120)
                or offline_since < created
            ):
                raise budget.BudgetDenied("recovery_quarantine_not_elapsed")
            db.add(
                InferenceSlotRelease(
                    reservation_id=r.id,
                    policy_version=POLICY,
                    quarantine_seconds=s.hosted_quarantine_seconds,
                    operator_reference=operator_reference,
                    offline_since=offline_since,
                    reason="offline_quarantine_liability_retained",
                    retained_tokens=r.tokens,
                    retained_micro_usd=r.micro_usd,
                )
            )
        return len(pending)


def snapshot(row: InferenceReservation) -> dict[str, object]:
    return {
        "id": row.id,
        "state": row.state,
        "reason": row.reason,
        "tokens": row.tokens,
        "micro_usd": row.micro_usd,
        "created_at": row.created_at.isoformat(),
    }
