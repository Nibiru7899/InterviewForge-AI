"""Runtime-only HTTP attempt journal. Persist through AgentCall, never from transport threads."""

import time
from collections.abc import Iterator
from contextlib import contextmanager
from contextvars import ContextVar
from dataclasses import dataclass, replace
from threading import Lock
from typing import Any


@dataclass(frozen=True)
class Attempt:
    ordinal: int
    request_bytes: int
    prompt_characters: int
    outcome: str = "in_flight"
    latency_ms: int | None = None
    http_status: int | None = None
    prompt_tokens: int | None = None
    completion_tokens: int | None = None
    returned_model_id: str | None = None
    schema_valid: bool | None = None
    prompt_cache_hit_tokens: int | None = None
    prompt_cache_miss_tokens: int | None = None
    finish_reason: str | None = None
    reasoning_tokens: int | None = None


class AttemptJournal:
    def __init__(self) -> None:
        self._lock = Lock()
        self._items: list[Attempt] = []

    def start(self, request_bytes: int, prompt_characters: int) -> int:
        with self._lock:
            ordinal = len(self._items) + 1
            self._items.append(Attempt(ordinal, request_bytes, prompt_characters))
            return ordinal

    def finish(self, ordinal: int, **fields: Any) -> None:
        with self._lock:
            self._items[ordinal - 1] = replace(self._items[ordinal - 1], **fields)

    def snapshot(self) -> tuple[Attempt, ...]:
        with self._lock:
            return tuple(self._items)


journal: ContextVar[AttemptJournal | None] = ContextVar("attempt_journal", default=None)


class SmokeBudget:
    """Shared across roles and worker threads; enforced immediately before HTTP."""

    def __init__(self, requests: int = 5, seconds: float = 90) -> None:
        if not 0 < requests <= 5 or not 0 < seconds <= 90:
            raise ValueError("Smoke limits exceed authorization")
        self.deadline = time.monotonic() + seconds
        self.limit = requests
        self.requests = 0
        self.rate_limited = False
        self._lock = Lock()

    def claim(self) -> bool:
        with self._lock:
            if (
                self.rate_limited
                or self.requests >= self.limit
                or time.monotonic() >= self.deadline
            ):
                return False
            self.requests += 1
            return True

    def stop_rate_limited(self) -> None:
        with self._lock:
            self.rate_limited = True


smoke_budget: ContextVar[SmokeBudget | None] = ContextVar("smoke_budget", default=None)


@contextmanager
def bounded_smoke(budget: SmokeBudget) -> Iterator[None]:
    token = smoke_budget.set(budget)
    try:
        yield
    finally:
        smoke_budget.reset(token)
