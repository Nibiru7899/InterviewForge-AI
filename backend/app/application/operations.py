"""Durable, session-scoped jobs; the database, not the executor, owns recovery."""

import time
from concurrent.futures import Future, ThreadPoolExecutor
from datetime import timedelta
from hashlib import sha256
from threading import Lock

from fastapi import HTTPException
from sqlalchemy import and_, func, or_, select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.agents.deepseek import shared_deadline
from app.application.interviews import (
    _aware,
    _owned_session,
    _stop_active_clock,
    finish_interview,
    start_or_resume_interview,
    submit_answer,
)
from app.application.reports import ensure_report
from app.infrastructure.crypto import decrypt_text, encrypt_text
from app.infrastructure.database import SessionLocal
from app.infrastructure.leases import LEASE_SECONDS, begin_heartbeat, worker_lease
from app.infrastructure.models import (
    AssessmentSession,
    InterviewOperation,
    InterviewTurn,
    User,
    new_id,
    now,
)

_executor = ThreadPoolExecutor(max_workers=4, thread_name_prefix="interview-operation")
_lock = Lock()
_running: dict[str, Future[None]] = {}
_admission_lock = Lock()
MAX_PENDING_OPERATIONS = 16
QUEUE_SECONDS = 120


def _admit(db: Session) -> None:
    db.execute(
        update(InterviewOperation)
        .where(
            InterviewOperation.active_slot == 1,
            or_(
                InterviewOperation.lease_expires_at <= now(),
                and_(
                    InterviewOperation.lease_expires_at.is_(None),
                    func.coalesce(InterviewOperation.queued_at, InterviewOperation.created_at)
                    <= now() - timedelta(seconds=QUEUE_SECONDS),
                ),
            ),
        )
        .values(
            active_slot=None,
            status="failed",
            failure_code="lease_expired",
            lease_owner=None,
            lease_expires_at=None,
            completed_at=now(),
        )
    )
    pending = (
        db.scalar(
            select(func.count())
            .select_from(InterviewOperation)
            .where(InterviewOperation.active_slot == 1)
        )
        or 0
    )
    with _lock:
        occupied = sum(not future.done() for future in _running.values())
    if max(pending, occupied) >= MAX_PENDING_OPERATIONS:
        raise HTTPException(
            429,
            "Interview processing is busy. Your draft is unchanged; retry shortly.",
            headers={"Retry-After": "5"},
        )


def operation_payload(operation: InterviewOperation) -> dict[str, object]:
    queued = operation.status == "preparing" and operation.lease_owner is None
    created = _aware(operation.created_at)
    return {
        "id": operation.id,
        "session_id": operation.session_id,
        "kind": operation.kind,
        "request_key": operation.idempotency_key,
        "phase": "queued" if queued else "working" if operation.active_slot == 1 else "finished",
        "processing_age_seconds": max(
            0, int((now() - created).total_seconds()) if created is not None else 0
        ),
        "status": "preparing" if operation.status == "running" else operation.status,
        "retryable": operation.status == "failed",
        "message": "Processing was interrupted. Retry safely."
        if operation.status == "failed"
        else None,
    }


def owned_operation(
    db: Session, user: User, session_id: str, operation_id: str
) -> InterviewOperation:
    _owned_session(db, user, session_id)
    recover_expired_session(db, session_id)
    operation = db.get(InterviewOperation, operation_id)
    if operation is None or operation.session_id != session_id:
        raise HTTPException(status_code=404, detail="Operation not found")
    return operation


def current_operation(db: Session, user: User, session_id: str) -> InterviewOperation | None:
    _owned_session(db, user, session_id)
    recover_expired_session(db, session_id)
    return db.scalar(
        select(InterviewOperation)
        .where(InterviewOperation.session_id == session_id)
        .order_by(InterviewOperation.created_at.desc(), InterviewOperation.id.desc())
    )


def require_idle(db: Session, session_id: str, user: User | None = None) -> None:
    if user:
        _owned_session(db, user, session_id)
    recover_expired_session(db, session_id)
    if db.scalar(
        select(InterviewOperation.id).where(
            InterviewOperation.session_id == session_id, InterviewOperation.active_slot == 1
        )
    ):
        raise HTTPException(status_code=409, detail="An interview operation is still processing")


def create_operation(
    db: Session,
    user: User,
    session_id: str,
    kind: str,
    key: str,
    answer: str | None = None,
) -> InterviewOperation:
    # Deliberately single-process admission, matching the verified deployment boundary.
    with _admission_lock:
        return _create_operation(db, user, session_id, kind, key, answer)


def _create_operation(
    db: Session, user: User, session_id: str, kind: str, key: str, answer: str | None
) -> InterviewOperation:
    session = _owned_session(db, user, session_id)
    # PostgreSQL serializes operation creation against deletion of this account.
    db.scalar(select(User).where(User.id == user.id).with_for_update())
    digest = sha256(f"{kind}\0{answer or ''}".encode()).hexdigest()
    existing = db.scalar(
        select(InterviewOperation).where(
            InterviewOperation.session_id == session_id, InterviewOperation.idempotency_key == key
        )
    )
    if existing:
        if existing.request_hash != digest:
            raise HTTPException(
                status_code=409, detail="Operation key belongs to a different request"
            )
        if existing.status == "failed":
            require_idle(db, session_id)
            _admit(db)
            existing.status, existing.active_slot, existing.failure_code = "preparing", 1, None
            existing.queued_at = now()
            existing.lease_owner = None
            existing.lease_expires_at = None
            try:
                db.commit()
            except IntegrityError as error:
                db.rollback()
                raise HTTPException(
                    status_code=409, detail="Another operation is processing"
                ) from error
        return existing
    require_idle(db, session_id)
    _admit(db)
    if db.scalar(
        select(InterviewTurn.id).where(
            InterviewTurn.session_id == session_id, InterviewTurn.status == "answered"
        )
    ):
        raise HTTPException(status_code=409, detail="Retry the interrupted answer operation first")
    if kind == "start" and session.status not in {"ready", "active", "paused"}:
        raise HTTPException(status_code=409, detail="This session cannot be started")
    if kind == "finish" and session.status not in {"active", "paused"}:
        raise HTTPException(status_code=409, detail="This session cannot be finished")
    turn = None
    if kind == "answer":
        if session.status != "active" or not answer or not answer.strip():
            raise HTTPException(
                status_code=409, detail="An active question and answer are required"
            )
        turn = db.scalar(
            select(InterviewTurn).where(
                InterviewTurn.session_id == session_id, InterviewTurn.status == "asked"
            )
        )
        if turn is None:
            raise HTTPException(status_code=409, detail="No question is waiting for an answer")
    operation = InterviewOperation(
        session_id=session_id,
        kind=kind,
        idempotency_key=key,
        request_hash=digest,
        turn_id=turn.id if turn else None,
        lease_owner=None,
        lease_expires_at=None,
        queued_at=now(),
    )
    _stop_active_clock(session)
    try:
        if turn:
            changed = db.execute(
                update(InterviewTurn)
                .where(InterviewTurn.id == turn.id, InterviewTurn.status == "asked")
                .values(
                    status="answered",
                    encrypted_answer=encrypt_text(answer or ""),
                    idempotency_key=key,
                    answered_at=now(),
                )
            )
            if changed.rowcount != 1:  # type: ignore[attr-defined]
                raise HTTPException(status_code=409, detail="This answer was already submitted")
        db.add(operation)
        db.commit()
    except IntegrityError as error:
        db.rollback()
        raise HTTPException(
            status_code=409, detail="Another operation claimed this session"
        ) from error
    return operation


def run_operation(operation_id: str) -> None:
    started = time.perf_counter()
    with SessionLocal() as db:
        operation = db.get(InterviewOperation, operation_id)
        if operation is None or operation.active_slot != 1:
            return
        owner = new_id()
        claimed = db.execute(
            update(InterviewOperation)
            .execution_options(synchronize_session="fetch")
            .where(
                InterviewOperation.id == operation_id,
                InterviewOperation.status == "preparing",
                InterviewOperation.active_slot == 1,
                func.coalesce(InterviewOperation.queued_at, InterviewOperation.created_at)
                > now() - timedelta(seconds=QUEUE_SECONDS),
                or_(
                    InterviewOperation.lease_expires_at.is_(None),
                    InterviewOperation.lease_expires_at > now(),
                ),
            )
            .values(
                status="evaluating" if operation.kind == "answer" else "running",
                lease_owner=owner,
                lease_expires_at=now() + timedelta(seconds=LEASE_SECONDS),
            )
        )
        db.commit()
        if claimed.rowcount != 1:  # type: ignore[attr-defined]
            return
        session = db.get(AssessmentSession, operation.session_id)
        user = db.get(User, session.user_id) if session else None
        if session is None or user is None:
            return
        token = worker_lease.set((operation_id, owner))
        heartbeat_stop, heartbeat_thread = begin_heartbeat(operation_id, owner)
        with shared_deadline(60.0):
            try:
                if operation.kind == "answer":
                    turn = db.get(InterviewTurn, operation.turn_id)
                    if turn is None or not turn.encrypted_answer:
                        raise ValueError("Missing persisted answer")
                    submit_answer(
                        db,
                        user,
                        session.id,
                        decrypt_text(turn.encrypted_answer),
                        operation.idempotency_key,
                    )
                elif operation.kind == "start":
                    start_or_resume_interview(db, user, session.id)
                elif session.status != "completed":
                    finish_interview(db, user, session.id)
                if session.status == "completed":
                    ensure_report(db, user, session)
                    db.commit()
                operation.status = "ready"
            except Exception:
                db.rollback()
                operation = db.get(InterviewOperation, operation_id)
                if operation is None or operation.lease_owner != owner:
                    heartbeat_stop.set()
                    heartbeat_thread.join(timeout=1)
                    worker_lease.reset(token)
                    return  # Privacy deletion won the race; never resurrect candidate data.
                expires = _aware(operation.lease_expires_at)
                if expires is None or expires <= now():
                    heartbeat_stop.set()
                    heartbeat_thread.join(timeout=1)
                    worker_lease.reset(token)
                    return  # Expired workers cannot commit failures over newer work either.
                operation.status, operation.failure_code = "failed", "processing_failed"
            operation.active_slot = None
            operation.completed_at = now()
            operation.execution_ms = int((time.perf_counter() - started) * 1000)
            created = _aware(operation.created_at)
            operation.latency_ms = (
                max(0, int((now() - created).total_seconds() * 1000))
                if created
                else operation.execution_ms
            )
            try:
                db.commit()
            finally:
                heartbeat_stop.set()
                heartbeat_thread.join(timeout=1)
                worker_lease.reset(token)

    from app.application.learning_execution import process_pending

    process_pending()


def dispatch(operation_id: str) -> None:
    with _lock:
        for key in list(_running):
            if _running[key].done():
                del _running[key]
        future = _running.get(operation_id)
        if future is None or future.done():
            _running[operation_id] = _executor.submit(run_operation, operation_id)


def dispatch_learning() -> None:
    from app.application.learning_execution import process_pending

    with _lock:
        previous = _running.get("learning-replans")
        if previous is None or previous.done():
            _running["learning-replans"] = _executor.submit(process_pending)


def drain_operations() -> None:
    # Called before database disposal/server shutdown, not on a request path.
    with _lock:
        pending = list(_running.values())
        _running.clear()
    for future in pending:
        future.result(timeout=60)


def recover_interrupted_operations() -> None:
    with SessionLocal() as db:
        db.execute(
            update(InterviewOperation)
            .where(
                InterviewOperation.active_slot == 1,
                or_(
                    InterviewOperation.lease_expires_at.is_(None),
                    InterviewOperation.lease_expires_at <= now(),
                ),
            )
            .values(
                active_slot=None,
                status="failed",
                failure_code="server_interrupted",
                completed_at=now(),
                lease_owner=None,
                lease_expires_at=None,
            )
        )
        db.commit()


def recover_expired_session(db: Session, session_id: str) -> None:
    from app.infrastructure.models import TranscriptionResult

    if db.scalar(
        select(TranscriptionResult.operation_id)
        .join(InterviewOperation, InterviewOperation.id == TranscriptionResult.operation_id)
        .where(
            InterviewOperation.session_id == session_id,
            TranscriptionResult.clock_restored.is_(False),
            TranscriptionResult.deadline_at <= now(),
        )
    ):
        from app.application.voice import lock, recover

        session = db.get(AssessmentSession, session_id)
        if session:
            lock(db, session.user_id)
            recover(db, session.user_id)
            db.commit()
            db.expire_all()
    changed = db.execute(
        update(InterviewOperation)
        .execution_options(synchronize_session="fetch")
        .where(
            InterviewOperation.session_id == session_id,
            InterviewOperation.active_slot == 1,
            or_(
                InterviewOperation.lease_expires_at <= now(),
                and_(
                    InterviewOperation.lease_expires_at.is_(None),
                    func.coalesce(InterviewOperation.queued_at, InterviewOperation.created_at)
                    <= now() - timedelta(seconds=QUEUE_SECONDS),
                ),
            ),
        )
        .values(
            active_slot=None,
            status="failed",
            failure_code="lease_expired",
            lease_owner=None,
            lease_expires_at=None,
            completed_at=now(),
        )
    )
    if changed.rowcount:  # type: ignore[attr-defined]
        db.commit()
        db.expire_all()
