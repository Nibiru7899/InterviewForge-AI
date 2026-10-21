"""Additive owner-scoped local-voice controls; existing transcription POST is retained."""

from typing import Annotated

from fastapi import APIRouter, Path
from pydantic import BaseModel, Field

from app.api.dependencies import CurrentUser, DbSession
from app.application import voice
from app.application.transcription import local_voice_capabilities

router = APIRouter(prefix="/api", tags=["voice"])
RequestKey = Annotated[str, Path(min_length=8, max_length=128)]


class VoicePreference(BaseModel):
    enabled: bool
    revision: int = Field(ge=0)


@router.get("/voice/consent")
def read_preference(user: CurrentUser, db: DbSession) -> VoicePreference:
    return VoicePreference(**voice.consent(db, user.id))


@router.put("/voice/consent")
def save_preference(body: VoicePreference, user: CurrentUser, db: DbSession) -> VoicePreference:
    return VoicePreference(**voice.set_consent(db, user.id, body.enabled, body.revision))


@router.get("/voice/capabilities")
def capabilities(user: CurrentUser) -> dict[str, object]:
    return local_voice_capabilities()


@router.get("/sessions/{session_id}/transcriptions/{request_id}")
def recover(
    session_id: str, request_id: RequestKey, user: CurrentUser, db: DbSession
) -> dict[str, object]:
    return voice.result(db, user.id, session_id, request_id)


@router.delete("/sessions/{session_id}/transcriptions/{request_id}")
def cancel(
    session_id: str, request_id: RequestKey, user: CurrentUser, db: DbSession
) -> dict[str, object]:
    return voice.cancel(db, user.id, session_id, request_id)
