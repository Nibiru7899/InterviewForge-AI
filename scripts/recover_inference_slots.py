"""Dry-run first. Never starts the API or contacts a provider."""

import argparse
import json
from datetime import datetime

from app.agents.budget import policy_hash
from app.agents.recovery import preview, release_slots, snapshot
from app.config import get_settings
from app.infrastructure.database import SessionLocal
from app.infrastructure.models import (
    InferenceBudget,
    InferenceReservation,
    InferenceSlotRelease,
    InterviewOperation,
    now,
)
from sqlalchemy import func, inspect, select, text


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("reservation_ids", nargs="+")
    parser.add_argument("--apply", action="store_true")
    parser.add_argument("--expected-fingerprint")
    parser.add_argument("--approval-reference")
    parser.add_argument("--acknowledge-api-stopped", action="store_true")
    parser.add_argument("--api-stopped-at", type=datetime.fromisoformat)
    args = parser.parse_args()
    if args.apply:
        if not args.expected_fingerprint or not args.approval_reference:
            parser.error("Apply requires the reviewed fingerprint and approval reference")
        released = release_slots(
            args.reservation_ids,
            expected_fingerprint=args.expected_fingerprint,
            operator_reference=args.approval_reference,
            api_stopped_acknowledged=args.acknowledge_api_stopped,
            offline_since=args.api_stopped_at,
        )
        print(json.dumps({"slots_released": released, "counter_delta": 0}))
    else:
        with SessionLocal() as db:
            if db.get_bind().dialect.name != "postgresql":
                parser.error("PostgreSQL is required")
            db.execute(text("SET TRANSACTION READ ONLY"))
            rows = list(
                db.scalars(
                    select(InferenceReservation)
                    .where(InferenceReservation.id.in_(args.reservation_ids))
                    .order_by(InferenceReservation.id)
                )
            )
            if len(rows) != len(set(args.reservation_ids)):
                parser.error("Reservation missing")
            released = (
                set(db.scalars(select(InferenceSlotRelease.reservation_id)))
                if (inspect(db.connection()).has_table("inference_slot_releases"))
                else set()
            )
            plan = preview(
                [snapshot(r) for r in rows],
                at=now(),
                quarantine_seconds=get_settings().hosted_quarantine_seconds,
                released_ids=released,
            )
            ledger = db.get(InferenceBudget, "application")
            assert ledger is not None
            plan["budget_before_and_after"] = {
                "requests": ledger.requests,
                "tokens": ledger.tokens,
                "micro_usd": ledger.micro_usd,
                "frozen": ledger.frozen,
                "policy_matches": ledger.policy_hash == policy_hash(),
                "remaining_requests": get_settings().inference_budget_requests - ledger.requests,
                "remaining_tokens": get_settings().inference_budget_tokens - ledger.tokens,
            }
            held = set(
                db.scalars(
                    select(InferenceReservation.id).where(
                        InferenceReservation.state.in_(("reserved", "dispatched", "unknown"))
                    )
                )
            )
            eligible = {str(r["id"]) for r in plan["reservations"] if r["age_eligible"]}
            plan["global_slots"] = {
                "before": len(held - released),
                "after_if_approved": len(held - released - eligible),
            }
            owners = {r.user_id for r in rows}
            owner_slots = []
            for owner in owners:
                owned = set(
                    db.scalars(
                        select(InferenceReservation.id).where(
                            InferenceReservation.user_id == owner,
                            InferenceReservation.state.in_(("reserved", "dispatched", "unknown")),
                        )
                    )
                )
                owner_slots.append(
                    {
                        "before": len(owned - released),
                        "after_if_approved": len(owned - released - eligible),
                    }
                )
            plan["affected_owner_slots"] = owner_slots
            plan["active_operations"] = db.scalar(
                select(func.count())
                .select_from(InterviewOperation)
                .where(InterviewOperation.active_slot == 1)
            )
            print(json.dumps(plan, indent=2))


if __name__ == "__main__":
    main()
