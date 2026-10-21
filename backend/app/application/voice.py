"""Owner-scoped speech input operations; no answers, scores or audio persistence."""

import asyncio
import hashlib
import json
import math
from datetime import timedelta
from typing import Any

from fastapi import HTTPException, Request
from sqlalchemy import func, null, or_, select
from sqlalchemy.orm import Session
from starlette.concurrency import run_in_threadpool

from app.application.asr_worker import supervisor
from app.application.interviews import _active_elapsed, _aware, _stop_active_clock
from app.application.transcription import FAILURES
from app.config import get_settings
from app.infrastructure.crypto import decrypt_bound, encrypt_bound
from app.infrastructure.database import SessionLocal
from app.infrastructure.models import (
    AssessmentSession,
    InterviewOperation,
    InterviewTurn,
    TranscriptionResult,
    User,
    VoiceConsent,
    new_id,
    now,
)


def lock(db: Session, uid: str) -> None:
    if db.scalar(select(User.id).where(User.id == uid).with_for_update()) is None:
        raise HTTPException(404, "Account unavailable")


def consent(db: Session, uid: str) -> dict[str, Any]:
    row = db.get(VoiceConsent, uid, populate_existing=True)
    return {"enabled": bool(row and row.enabled), "revision": row.revision if row else 0}


def owned(db: Session, uid: str, sid: str) -> AssessmentSession:
    session = db.get(AssessmentSession, sid, populate_existing=True)
    if session is None or session.user_id != uid:
        raise HTTPException(404, "Session not found")
    return session


def operation(db: Session, sid: str, key: str) -> InterviewOperation | None:
    found = db.scalar(
        select(InterviewOperation)
        .where(
            InterviewOperation.session_id == sid,
            InterviewOperation.idempotency_key == key,
        )
        .execution_options(populate_existing=True)
    )
    if found and found.kind != "transcribe":
        raise HTTPException(409, "Request identity belongs to another operation")
    return found


def restore(
    db: Session,
    session: AssessmentSession,
    op: InterviewOperation,
    cache: TranscriptionResult,
    status: str,
    code: str | None,
) -> None:
    if cache.clock_restored:
        return
    ended = now()
    start = _aware(op.created_at)
    assert start is not None
    deadline = _aware(cache.deadline_at) or ended
    excluded = max(0, math.ceil((min(ended, deadline) - start).total_seconds()))
    cache.excluded_seconds, cache.clock_restored = excluded, True
    cache.phase = status
    op.status, op.failure_code = status, code
    op.active_slot, op.completed_at = None, ended
    op.lease_owner = None
    if session.status == "active":
        # After a crash, only the bounded processing interval is excluded.
        session.active_started_at = min(ended, deadline)


def recover(db: Session, uid: str, force: bool = False, restart: bool = False) -> None:
    current = db.get(VoiceConsent, uid, populate_existing=True)
    for op, cache, session in db.execute(
        select(InterviewOperation, TranscriptionResult, AssessmentSession)
        .join(TranscriptionResult, TranscriptionResult.operation_id == InterviewOperation.id)
        .join(AssessmentSession, AssessmentSession.id == InterviewOperation.session_id)
        .where(AssessmentSession.user_id == uid)
        .where(
            or_(
                TranscriptionResult.encrypted_payload.is_not(None),
                TranscriptionResult.clock_restored.is_(False),
            )
        )
    ):
        expired = (_aware(cache.expires_at) or now()) <= now()
        revoked = not current or not current.enabled or current.revision != cache.consent_revision
        turn = db.get(InterviewTurn, op.turn_id) if op.turn_id else None
        if expired or revoked or force or turn is None or turn.status != "asked":
            cache.encrypted_payload = None
        if not cache.clock_restored and (
            force or restart or revoked or ((_aware(cache.deadline_at) or now()) <= now())
        ):
            supervisor.cancel(op.id)
            restore(
                db, session, op, cache, "failed", "voice_revoked" if revoked else "asr_interrupted"
            )


def housekeeping(restart: bool = False) -> None:
    with SessionLocal() as db:
        ids = list(
            db.scalars(
                select(AssessmentSession.user_id)
                .join(InterviewOperation, InterviewOperation.session_id == AssessmentSession.id)
                .join(
                    TranscriptionResult, TranscriptionResult.operation_id == InterviewOperation.id
                )
                .where(
                    or_(
                        TranscriptionResult.encrypted_payload.is_not(None),
                        TranscriptionResult.clock_restored.is_(False),
                    )
                )
                .distinct()
            )
        )
    for uid in ids:
        with SessionLocal() as db:
            if db.scalar(select(User.id).where(User.id == uid).with_for_update()) is not None:
                recover(db, uid, restart=restart)
                db.commit()


def set_consent(db: Session, uid: str, enabled: bool, revision: int) -> dict[str, Any]:
    lock(db, uid)
    old = db.get(VoiceConsent, uid, populate_existing=True)
    if (old.revision if old else 0) != revision:
        raise HTTPException(409, "Voice consent changed; reload it before saving")
    if old is None:
        old = VoiceConsent(user_id=uid, enabled=enabled)
        db.add(old)
    else:
        old.enabled, old.revision = enabled, old.revision + 1
    db.flush()
    if not enabled:
        recover(db, uid)
    db.commit()
    return consent(db, uid)


def result(db: Session, uid: str, sid: str, key: str) -> dict[str, Any]:
    owned(db, uid, sid)
    lock(db, uid)
    recover(db, uid)
    op = operation(db, sid, key)
    if op is None:
        raise HTTPException(404, "Transcription request not found")
    cache = db.get(TranscriptionResult, op.id)
    payload: dict[str, Any] = {
        "operation_id": op.id,
        "request_id": key,
        "status": op.status,
        "error": op.failure_code,
        "phase": cache.phase if cache else "failed",
        "expires_at": (_aware(cache.expires_at) or now()).isoformat() if cache else None,
    }
    if cache and cache.encrypted_payload:
        payload.update(json.loads(decrypt_bound(cache.encrypted_payload, f"asr:{uid}:{op.id}")))
    elif op.status == "ready":
        payload["status"] = "expired"
    db.commit()
    return payload


def cancel(db: Session, uid: str, sid: str, key: str) -> dict[str, Any]:
    lock(db, uid)
    session = owned(db, uid, sid)
    op = operation(db, sid, key)
    if op is None:
        # A pre-upload cancellation also fences a late POST with this identity.
        op = InterviewOperation(
            session_id=sid,
            kind="transcribe",
            idempotency_key=key,
            request_hash="cancelled",
            status="failed",
            active_slot=null(),
            failure_code="cancelled",
            completed_at=now(),
        )
        db.add(op)
    else:
        supervisor.cancel(op.id)
        cache = db.get(TranscriptionResult, op.id)
        if cache:
            cache.encrypted_payload = None
            restore(db, session, op, cache, "failed", "cancelled")
        op.status, op.failure_code = "failed", "cancelled"
    db.commit()
    return {"status": "cancelled", "request_id": key}


def _admit(
    request: Request, db: Session, uid: str, sid: str
) -> tuple[str, str, str | None, bool, dict[str, Any]]:
    try:
        key = request.headers.get("idempotency-key") or new_id()
        if not 8 <= len(key) <= 128:
            raise HTTPException(422, "Use an 8–128 character request identity")
        lock(db, uid)
        session = owned(db, uid, sid)
        recover(db, uid)
        permission = consent(db, uid)
        if not permission["enabled"]:
            raise HTTPException(403, "Enable local voice consent before recording")
        existing = operation(db, sid, key)
        if existing and existing.failure_code == "cancelled":
            raise HTTPException(409, "This recording was cancelled; start a new request")
        if request.headers.get("content-type", "").split(";")[0] not in {
            "audio/webm",
            "audio/ogg",
            "audio/wav",
            "audio/mp4",
            "audio/x-wav",
        }:
            raise HTTPException(422, "Unsupported audio format")
        if existing and existing.status != "ready":
            raise HTTPException(
                409, "Request is processing or failed; recover status before retrying"
            )
        if not existing:
            if session.status != "active":
                raise HTTPException(409, "Resume the interview before recording")
            if _active_elapsed(session) >= session.time_budget_seconds:
                raise HTTPException(409, "Interview time budget exhausted")
            if db.scalar(
                select(InterviewOperation.id).where(
                    InterviewOperation.session_id == sid, InterviewOperation.active_slot == 1
                )
            ):
                raise HTTPException(409, "Another operation is processing")
            turn = db.scalar(
                select(InterviewTurn).where(
                    InterviewTurn.session_id == sid, InterviewTurn.status == "asked"
                )
            )
            if turn is None:
                raise HTTPException(409, "No current question")
            count = (
                db.scalar(
                    select(func.count())
                    .select_from(InterviewOperation)
                    .where(
                        InterviewOperation.turn_id == turn.id,
                        InterviewOperation.kind == "transcribe",
                    )
                )
                or 0
            )
            recent = (
                db.scalar(
                    select(func.count())
                    .select_from(InterviewOperation)
                    .join(AssessmentSession, AssessmentSession.id == InterviewOperation.session_id)
                    .where(
                        AssessmentSession.user_id == uid,
                        InterviewOperation.kind == "transcribe",
                        InterviewOperation.created_at > now() - timedelta(minutes=1),
                    )
                )
                or 0
            )
            excluded = (
                db.scalar(
                    select(func.sum(TranscriptionResult.excluded_seconds))
                    .join(
                        InterviewOperation,
                        InterviewOperation.id == TranscriptionResult.operation_id,
                    )
                    .where(InterviewOperation.turn_id == turn.id)
                )
                or 0
            )
            allowance = 15 + get_settings().asr_timeout_seconds
            if count >= 3 or recent >= 6 or excluded + allowance > 90:
                raise HTTPException(
                    429, "Voice retry/time allowance reached; typed input is available"
                )
            op = InterviewOperation(
                session_id=sid,
                turn_id=turn.id,
                kind="transcribe",
                idempotency_key=key,
                request_hash="uploading",
                status="running",
                lease_owner=new_id(),
                lease_expires_at=now() + timedelta(seconds=allowance),
            )
            _stop_active_clock(session)
            db.add(op)
            db.flush()
            db.add(
                TranscriptionResult(
                    operation_id=op.id,
                    consent_revision=permission["revision"],
                    expires_at=now() + timedelta(minutes=10),
                    deadline_at=op.lease_expires_at,
                )
            )
            db.commit()
        else:
            op = existing
            db.commit()
        return key, op.id, op.lease_owner, bool(existing), permission
    except BaseException:
        db.rollback()
        raise


def _execute(
    db: Session,
    uid: str,
    sid: str,
    provider: Any,
    key: str,
    oid: str,
    lease: str | None,
    existing: bool,
    permission: dict[str, Any],
    audio: bytes,
) -> dict[str, Any]:
    try:
        fingerprint = hashlib.sha256(audio).hexdigest()
        lock(db, uid)
        refreshed = db.get(InterviewOperation, oid, populate_existing=True)
        if refreshed is None or refreshed.failure_code == "cancelled":
            raise HTTPException(409, "Recording cancelled")
        op = refreshed
        if existing:
            if op.request_hash != fingerprint:
                raise HTTPException(409, "Request identity was used with different audio")
            cached = result(db, uid, sid, key)
            if "text" not in cached:
                raise HTTPException(410, "Transcript expired or consumed; record again")
            return cached
        permission_now = consent(db, uid)
        if (
            op.active_slot != 1
            or op.lease_owner != lease
            or not permission_now["enabled"]
            or permission_now["revision"] != permission["revision"]
        ):
            raise HTTPException(409, "Recording permission or operation changed")
        op.request_hash = fingerprint
        uploading_cache = db.get(TranscriptionResult, oid)
        assert uploading_cache is not None
        uploading_cache.phase = "transcribing"
        db.commit()
        payload = provider(audio, oid)
        lock(db, uid)
        session = owned(db, uid, sid)
        refreshed = db.get(InterviewOperation, oid, populate_existing=True)
        if refreshed is None:
            raise HTTPException(409, "Recording no longer exists")
        op = refreshed
        cache = db.get(TranscriptionResult, oid, populate_existing=True)
        current = consent(db, uid)
        turn = db.get(InterviewTurn, op.turn_id) if op and op.turn_id else None
        if (
            op is None
            or cache is None
            or op.lease_owner != lease
            or op.active_slot != 1
            or not current["enabled"]
            or current["revision"] != permission["revision"]
            or turn is None
            or turn.status != "asked"
            or session.status != "active"
            or (_aware(op.lease_expires_at) or now()) <= now()
        ):
            raise HTTPException(409, "Recording result is stale; typed draft is unchanged")
        cache.encrypted_payload = encrypt_bound(json.dumps(payload), f"asr:{uid}:{oid}")
        cache.expires_at = now() + timedelta(minutes=10)
        restore(db, session, op, cache, "ready", None)
        db.commit()
        return {
            **payload,
            "operation_id": oid,
            "request_id": key,
            "status": "ready",
            "expires_at": (_aware(cache.expires_at) or now()).isoformat(),
        }
    finally:
        db.rollback()


def _cleanup(
    uid: str, sid: str, oid: str, lease: str | None, code: str = "transcription_failed"
) -> None:
    with SessionLocal() as cleanup:
        if cleanup.get(User, uid):
            lock(cleanup, uid)
            saved = cleanup.get(InterviewOperation, oid, populate_existing=True)
            cache = cleanup.get(TranscriptionResult, oid, populate_existing=True)
            cleanup_session = cleanup.get(AssessmentSession, sid)
            if (
                saved
                and cache
                and cleanup_session
                and saved.active_slot == 1
                and saved.lease_owner == lease
            ):
                restore(cleanup, cleanup_session, saved, cache, "failed", code)
            cleanup.commit()


async def transcribe_request(
    request: Request, db: Session, uid: str, sid: str, provider: Any
) -> dict[str, Any]:
    # PostgreSQL row locks must never block the event loop. Each synchronous
    # phase commits/rolls back before upload or inference can yield.
    key, oid, lease, existing, permission = await run_in_threadpool(_admit, request, db, uid, sid)
    failure = "upload_interrupted"
    try:
        audio = bytearray()
        async with asyncio.timeout(15):
            async for chunk in request.stream():
                if len(audio) + len(chunk) > 8 * 1024 * 1024:
                    raise HTTPException(413, "Recording exceeds 8 MiB")
                audio.extend(chunk)
        return await run_in_threadpool(
            _execute, db, uid, sid, provider, key, oid, lease, existing, permission, bytes(audio)
        )
    except TimeoutError as error:
        failure = "upload_timeout"
        raise HTTPException(408, "Audio upload timed out; typed draft is unchanged") from error
    except HTTPException as error:
        failure = next(
            (code for code, (_, message) in FAILURES.items() if message == error.detail),
            {408: "upload_timeout", 413: "upload_too_large"}.get(
                error.status_code, "transcription_failed"
            ),
        )
        raise
    finally:
        await run_in_threadpool(_cleanup, uid, sid, oid, lease, failure)
