"""Explicit opt-in download/preload; never invoked by the interview endpoint."""

from app.config import get_settings


def main() -> None:
    from faster_whisper import WhisperModel

    settings = get_settings()
    WhisperModel(settings.asr_model, device="cpu", compute_type="int8")
    print(f"Local CPU ASR model ready: {settings.asr_model}")


if __name__ == "__main__":
    main()
