"""Operator-only SELECT diagnostics. No provider I/O or candidate content."""

import json
from datetime import timedelta

from app.agents import budget
from app.config import get_settings
from app.infrastructure.database import SessionLocal
from app.infrastructure.models import (
    AgentCall,
    InferenceBudget,
    InferenceReceipt,
    InferenceReservation,
    now,
)
from sqlalchemy import func, inspect, select, text


def main() -> None:
    with SessionLocal() as db:
        if db.get_bind().dialect.name != "postgresql":
            raise RuntimeError("PostgreSQL operator diagnostics required")
        db.execute(text("SET TRANSACTION READ ONLY"))
        ledger = db.get(InferenceBudget, "application")
        states = list(
            db.execute(
                select(
                    InferenceReservation.state,
                    func.count(),
                    func.sum(InferenceReservation.tokens),
                    func.sum(InferenceReservation.micro_usd),
                ).group_by(InferenceReservation.state)
            )
        )
        occupied = (
            db.scalar(
                select(func.count())
                .select_from(InferenceReservation)
                .where(budget.active_condition())
            )
            or 0
        )
        oldest = db.scalar(
            select(func.min(InferenceReservation.created_at)).where(
                InferenceReservation.state == "unknown"
            )
        )
        rows = list(
            db.execute(
                select(
                    AgentCall.agent_role,
                    AgentCall.failure_code,
                    func.count(),
                    func.avg(AgentCall.latency_ms),
                    func.max(AgentCall.latency_ms),
                )
                .where(AgentCall.created_at >= now() - timedelta(days=1))
                .group_by(AgentCall.agent_role, AgentCall.failure_code)
            )
        )
        summary = {
            "initialized": ledger is not None,
            "policy_matches": bool(ledger and ledger.policy_hash == budget.policy_hash()),
            "frozen": bool(ledger and ledger.frozen),
            "states": [
                {"state": s, "count": c, "tokens": t, "micro_usd": m} for s, c, t, m in states
            ],
            "global_occupied": occupied,
            "global_available": max(0, get_settings().inference_global_concurrency - occupied),
            "oldest_unknown_at": oldest,
            "timeout_rate": sum(r[2] for r in rows if r[1] == "timeout") / sum(r[2] for r in rows)
            if rows
            else None,
            "last_24h": [
                {
                    "agent": a,
                    "failure": f,
                    "count": c,
                    "mean_latency_ms": avg,
                    "max_latency_ms": maximum,
                }
                for a, f, c, avg, maximum in rows
            ],
            "action": "unknown liabilities require metadata reconciliation or reviewed offline "
            "quarantine; never reset ledger"
            if oldest
            else "none",
        }
        if inspect(db.connection()).has_table("inference_receipts"):
            summary["receipt_counts"] = {
                "total": db.scalar(select(func.count()).select_from(InferenceReceipt)),
                "unfinished": db.scalar(
                    select(func.count())
                    .select_from(InferenceReceipt)
                    .where(InferenceReceipt.finished_at.is_(None))
                ),
            }
        else:
            summary["receipt_counts"] = "migration_0021_required"
        print(json.dumps(summary, indent=2, default=str))


if __name__ == "__main__":
    main()
