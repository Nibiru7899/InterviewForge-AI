"""Fence every worker commit against a durable operation lease."""

from contextvars import ContextVar
from datetime import timedelta
from threading import Event, Thread

from sqlalchemy import event, select, update
from sqlalchemy.orm import Session

from app.infrastructure.database import SessionLocal
from app.infrastructure.models import InterviewOperation, now

LEASE_SECONDS = 120
worker_lease: ContextVar[tuple[str, str] | None] = ContextVar("worker_lease", default=None)


@event.listens_for(Session, "before_commit")
def fence_commit(db: Session) -> None:
    expected = worker_lease.get()
    if expected is None:
        return
    operation_id, owner = expected
    # PostgreSQL locks this row through commit. SQLite already serializes writes.
    valid = db.scalar(
        select(InterviewOperation.id)
        .where(
            InterviewOperation.id == operation_id,
            InterviewOperation.lease_owner == owner,
            InterviewOperation.lease_expires_at > now(),
        )
        .with_for_update()
    )
    if valid is None:
        raise RuntimeError("Operation lease no longer belongs to this worker")


def heartbeat(operation_id: str, owner: str, stop: Event) -> None:
    while not stop.wait(10):
        try:
            with SessionLocal() as db:
                changed = db.execute(
                    update(InterviewOperation)
                    .where(
                        InterviewOperation.id == operation_id,
                        InterviewOperation.lease_owner == owner,
                        InterviewOperation.active_slot == 1,
                        InterviewOperation.lease_expires_at > now(),
                    )
                    .values(lease_expires_at=now() + timedelta(seconds=LEASE_SECONDS))
                )
                db.commit()
                if changed.rowcount != 1:  # type: ignore[attr-defined]
                    return
        except Exception:
            # Failure to renew does not bypass fencing. Expiry makes late commits fail.
            continue


def begin_heartbeat(operation_id: str, owner: str) -> tuple[Event, Thread]:
    stop = Event()
    thread = Thread(
        target=heartbeat, args=(operation_id, owner, stop), daemon=True, name="operation-lease"
    )
    thread.start()
    return stop, thread
