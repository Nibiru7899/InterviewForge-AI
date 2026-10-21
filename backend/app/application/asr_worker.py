"""Single warm native process. No DB credentials, candidate state or downloads in child."""

import io
import multiprocessing as mp
import os
import threading
import time
from typing import Any


def resident_bytes(pid: int) -> int:
    if os.name == "nt":
        import ctypes
        from ctypes import wintypes

        class Counters(ctypes.Structure):
            _fields_ = [("cb", wintypes.DWORD), ("faults", wintypes.DWORD)] + [
                (name, ctypes.c_size_t)
                for name in (
                    "peak_ws",
                    "ws",
                    "peak_paged",
                    "paged",
                    "peak_nonpaged",
                    "nonpaged",
                    "pagefile",
                    "peak_pagefile",
                )
            ]

        kernel = ctypes.WinDLL("kernel32", use_last_error=True)
        kernel.OpenProcess.restype = wintypes.HANDLE
        kernel.CloseHandle.argtypes = [wintypes.HANDLE]
        handle = kernel.OpenProcess(0x410, False, pid)
        if not handle:
            return 0
        try:
            info = Counters()
            info.cb = ctypes.sizeof(info)
            psapi = ctypes.WinDLL("psapi")
            psapi.GetProcessMemoryInfo.argtypes = [wintypes.HANDLE, ctypes.c_void_p, wintypes.DWORD]
            return (
                int(info.peak_ws)
                if psapi.GetProcessMemoryInfo(handle, ctypes.byref(info), info.cb)
                else 0
            )
        finally:
            kernel.CloseHandle(handle)
    try:
        with open(f"/proc/{pid}/statm", encoding="ascii") as source:
            return int(source.read().split()[1]) * int(getattr(os, "sysconf")("SC_PAGE_SIZE"))
    except (OSError, ValueError, IndexError):
        return 0


def decode(audio: bytes) -> tuple[Any, float]:
    """Decode once, bound actual samples, then hand a waveform to Whisper."""
    import av
    import numpy as np

    chunks = []
    samples = 0
    with av.open(io.BytesIO(audio), mode="r") as container:
        if not set(container.format.name.split(",")) & {
            "wav",
            "ogg",
            "matroska",
            "webm",
            "mov",
            "mp4",
        }:
            raise ValueError("unsupported_format")
        if len(container.streams.audio) != 1 or len(container.streams.video):
            raise ValueError("unsupported_streams")
        stream = container.streams.audio[0]
        if stream.codec_context.channels > 2:
            raise ValueError("unsupported_channels")
        resampler = av.AudioResampler(format="fltp", layout="mono", rate=16000)
        for frame in container.decode(stream):
            for normalized in resampler.resample(frame):
                samples += normalized.samples
                if samples > 90 * 16000:
                    raise ValueError("duration_limit")
                chunks.append(normalized.to_ndarray().reshape(-1))
        for normalized in resampler.resample(None):
            samples += normalized.samples
            if samples > 90 * 16000:
                raise ValueError("duration_limit")
            chunks.append(normalized.to_ndarray().reshape(-1))
    if not samples:
        raise ValueError("empty_audio")
    return np.concatenate(chunks), samples / 16000


def failure_code(error: Exception, phase: str) -> str:
    """Only fixed codes cross the child boundary; runtime failures are not bad audio."""
    if isinstance(error, ImportError):
        return "model_unavailable"
    if phase == "decode":
        code = str(error)
        return (
            code
            if code
            in {
                "unsupported_format",
                "unsupported_streams",
                "unsupported_channels",
                "duration_limit",
                "empty_audio",
            }
            else "invalid_audio"
        )
    if phase == "load":
        return "model_unavailable"
    return "worker_failure"


def child(connection: Any, model_name: str) -> None:
    # A closed parent pipe ends idle workers. The child never publishes application state.
    model = None
    try:
        while True:
            audio = connection.recv_bytes()
            started = time.perf_counter()
            phase = "decode"
            try:
                waveform, duration = decode(audio)
                decode_ms = round((time.perf_counter() - started) * 1000)
                load_ms = 0
                if model is None:
                    phase = "load"
                    import onnxruntime

                    onnxruntime.disable_telemetry_events()
                    from faster_whisper import WhisperModel

                    load_start = time.perf_counter()
                    model = WhisperModel(
                        model_name,
                        device="cpu",
                        compute_type="int8",
                        local_files_only=True,
                        cpu_threads=4,
                        num_workers=1,
                    )
                    load_ms = round((time.perf_counter() - load_start) * 1000)
                phase = "inference"
                inference_start = time.perf_counter()
                segments, _ = model.transcribe(
                    waveform,
                    language="en",
                    beam_size=1,
                    temperature=0,
                    vad_filter=True,
                    condition_on_previous_text=False,
                )
                text = " ".join(segment.text.strip() for segment in segments).strip()
                inference_ms = round((time.perf_counter() - inference_start) * 1000)
                if not text:
                    connection.send({"error": "no_speech"})
                    continue
                elapsed = round((time.perf_counter() - started) * 1000)
                connection.send(
                    {
                        "text": text,
                        "audio_seconds": round(duration, 3),
                        "processing_ms": elapsed,
                        "real_time_factor": round(elapsed / 1000 / duration, 3),
                        "language": "en",
                        "model": model_name,
                        "provider": "faster-whisper",
                        "decode_ms": decode_ms,
                        "load_ms": load_ms,
                        "inference_ms": inference_ms,
                    }
                )
            except Exception as error:
                connection.send({"error": failure_code(error, phase)})
    except (EOFError, BrokenPipeError, OSError):
        pass
    finally:
        connection.close()


def supervised_child(connection: Any, model_name: str, target: Any) -> None:
    parent = mp.parent_process()
    if parent is not None:

        def parent_exit() -> None:
            parent.join()
            # A dead API cannot enforce timeouts or reap native work. Release this
            # child even while its target is blocked rather than waiting for pipe IO.
            os._exit(0)

        threading.Thread(target=parent_exit, daemon=True, name="asr-parent-exit").start()
    target(connection, model_name)


class Supervisor:
    def __init__(self, target: Any = child) -> None:
        self.target = target
        self.slot = threading.Lock()
        self.guard = threading.RLock()
        self.process: Any = None
        self.connection: Any = None
        self.current: str | None = None
        self.cancelled = threading.Event()
        self.cancelled_jobs: dict[str, float] = {}

    def close(self) -> None:
        with self.guard:
            if self.process:
                # Idle workers can release native runtime resources on pipe EOF.
                # Active cancellation/timeout still terminates immediately.
                if self.current is None and self.connection:
                    self.connection.close()
                    self.connection = None
                    self.process.join(timeout=1)
                if self.process.is_alive():
                    self.process.terminate()
                    self.process.join(timeout=2)
                if self.process.is_alive():
                    self.process.kill()
                    self.process.join(timeout=2)
                self.process.close()
                self.process = None
            if self.connection:
                self.connection.close()
                self.connection = None

    def cancel(self, identity: str) -> None:
        with self.guard:
            self.cancelled_jobs[identity] = time.monotonic()
            if len(self.cancelled_jobs) > 1024:
                del self.cancelled_jobs[next(iter(self.cancelled_jobs))]
            if self.current == identity:
                self.cancelled.set()
                self.close()

    def run(
        self, audio: bytes, identity: str, model: str, timeout: float, memory_mb: int
    ) -> dict[str, Any]:
        if not self.slot.acquire(blocking=False):
            raise RuntimeError("busy")
        started = time.perf_counter()
        peak = 0
        try:
            with self.guard:
                self.cancelled_jobs = {
                    key: stamp
                    for key, stamp in self.cancelled_jobs.items()
                    if time.monotonic() - stamp < 120
                }
                if identity in self.cancelled_jobs:
                    raise RuntimeError("cancelled")
                self.current = identity
                self.cancelled.clear()
                if self.process is None or not self.process.is_alive():
                    self.close()
                    context = mp.get_context("spawn")
                    self.connection, receiver = context.Pipe()
                    self.process = context.Process(
                        target=supervised_child, args=(receiver, model, self.target), daemon=True
                    )
                    self.process.start()
                    receiver.close()
                connection = self.connection
                pid = self.process.pid

            def send() -> None:
                try:
                    connection.send_bytes(audio)
                except (OSError, EOFError):
                    pass  # The supervisor handles worker death and timeout below.

            sender = threading.Thread(target=send, daemon=True)
            sender.start()
            while time.perf_counter() - started < timeout:
                if self.cancelled.is_set():
                    raise RuntimeError("cancelled")
                peak = max(peak, resident_bytes(pid))
                if memory_mb and peak > memory_mb * 1024 * 1024:
                    raise RuntimeError("resource_limit")
                if connection.poll(0.05):
                    result: dict[str, Any] = connection.recv()
                    result["peak_rss_bytes"] = peak
                    result["total_ms"] = round((time.perf_counter() - started) * 1000)
                    return result
            raise RuntimeError("timeout")
        except (EOFError, OSError) as error:
            self.close()
            raise RuntimeError(
                "cancelled" if self.cancelled.is_set() else "worker_interrupted"
            ) from error
        except RuntimeError:
            self.close()
            raise
        finally:
            self.current = None
            self.slot.release()


supervisor = Supervisor()
