"""Optional local speech input; never evaluates or persists candidate answers."""

import os
from importlib.util import find_spec
from pathlib import Path
from uuid import uuid4

from fastapi import HTTPException

from app.application.asr_worker import supervisor
from app.config import get_settings

FAILURES = {
    "invalid_audio": (422, "Invalid recording; record again or type your answer"),
    "unsupported_format": (422, "Unsupported recording format"),
    "unsupported_streams": (422, "Recording must contain one audio stream and no video"),
    "unsupported_channels": (422, "Recording supports at most two channels"),
    "duration_limit": (422, "Recording exceeds the audio duration limit"),
    "empty_audio": (422, "Recording is empty"),
    "no_speech": (422, "No speech was detected; record again or type your answer"),
    "busy": (503, "Local transcription is busy; try again shortly"),
    "model_unavailable": (503, "Local voice model is unavailable; type your answer"),
    "worker_failure": (503, "Local transcription failed; type or record again"),
    "worker_interrupted": (503, "Local transcription was interrupted; type or record again"),
    "resource_limit": (503, "Local transcription resource limit reached"),
    "timeout": (504, "Local transcription timed out; type or record again"),
    "cancelled": (409, "Recording cancelled; your typed answer is unchanged"),
}


def failure(code: str) -> HTTPException:
    status, message = FAILURES.get(code, FAILURES["worker_failure"])
    return HTTPException(status, message)


def local_voice_capabilities() -> dict[str, object]:
    settings = get_settings()
    root = Path(os.environ.get("HF_HOME", str(Path.home() / ".cache/huggingface")))
    cache = Path(os.environ.get("HF_HUB_CACHE", str(root / "hub")))
    cached = any(
        cache.glob(f"models--Systran--faster-whisper-{settings.asr_model}/snapshots/*/model.bin")
    )
    dependency = all(
        find_spec(name) is not None
        for name in ("faster_whisper", "av", "onnxruntime", "ctranslate2", "numpy")
    )
    enabled = settings.asr_engine != "disabled"
    return {
        "enabled": enabled,
        "dependency_available": dependency,
        "model_cached": cached,
        "availability": "disabled"
        if not enabled
        else "dependency_unavailable"
        if not dependency
        else "cache_missing"
        if not cached
        else "cache_present_unverified",
        "busy": supervisor.slot.locked(),
        "recording_seconds": 60,
        "upload_bytes": 8388608,
    }


def transcribe(audio: bytes, identity: str | None = None) -> dict[str, object]:
    settings = get_settings()
    if settings.asr_engine == "disabled":
        raise HTTPException(503, "Local transcription is disabled; typed input remains available")
    if not audio or len(audio) > 8 * 1024 * 1024:
        raise HTTPException(422, "Record audio smaller than 8 MiB")
    try:
        result = supervisor.run(
            audio,
            identity or str(uuid4()),
            settings.asr_model,
            settings.asr_timeout_seconds,
            settings.asr_memory_limit_mb,
        )
    except RuntimeError as error:
        raise failure(str(error)) from error
    if "error" in result:
        raise failure(str(result["error"]))
    return result
