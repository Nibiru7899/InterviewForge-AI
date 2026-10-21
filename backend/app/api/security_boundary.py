"""Bound request bodies and authentication abuse without changing auth transport."""

import asyncio
import re
import time
from collections import deque
from threading import Lock

from starlette.exceptions import HTTPException
from starlette.middleware.trustedhost import TrustedHostMiddleware
from starlette.responses import JSONResponse
from starlette.types import ASGIApp, Message, Receive, Scope, Send

from app.config import get_settings

MAX_REQUEST_BYTES = 16 * 1024 * 1024
AUTH_LIMIT = 30
_attempts: dict[str, deque[float]] = {}
_lock = Lock()


def auth_admitted(address: str) -> bool:
    current = time.monotonic()
    with _lock:
        expired = [
            key for key, values in _attempts.items() if not values or values[-1] <= current - 60
        ]
        for key in expired:
            del _attempts[key]
        if address not in _attempts and len(_attempts) >= 4096:
            return False
        values = _attempts.setdefault(address, deque())
        while values and values[0] <= current - 60:
            values.popleft()
        if len(values) >= AUTH_LIMIT:
            return False
        values.append(current)
        return True


class SecurityBoundary:
    def __init__(self, app: ASGIApp) -> None:
        self.app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return

        async def safe_send(message: Message) -> None:
            if message["type"] == "http.response.start":
                headers = list(message.get("headers", []))
                headers.extend(
                    [
                        (b"x-content-type-options", b"nosniff"),
                        (b"x-frame-options", b"DENY"),
                        (b"referrer-policy", b"no-referrer"),
                        (b"cache-control", b"no-store"),
                    ]
                )
                message = {**message, "headers": headers}
            await send(message)

        settings = get_settings()
        if settings.environment == "production" and scope["path"] in {
            "/docs",
            "/redoc",
            "/openapi.json",
        }:
            await JSONResponse({"detail": "Not Found"}, 404)(scope, receive, safe_send)
            return
        if settings.environment == "production" and scope["path"].rstrip("/") in {
            "/api/auth/login",
            "/api/auth/register",
        }:
            peer = scope.get("client") or ("unknown", 0)
            if not auth_admitted(str(peer[0])):
                await JSONResponse(
                    {"detail": "Too many authentication attempts. Try again shortly."},
                    429,
                    headers={"Retry-After": "60"},
                )(scope, receive, safe_send)
                return
        messages: list[Message] = []
        application = (
            TrustedHostMiddleware(self.app, allowed_hosts=settings.allowed_hosts)
            if settings.environment == "production"
            else self.app
        )
        if scope["method"] == "POST" and re.fullmatch(
            r"/api/sessions/[^/]+/transcriptions/?", scope["path"]
        ):
            # Authenticate/admit before consuming audio; retain bounded receive protection.
            size = 0
            deadline = time.monotonic() + 15

            async def bounded_receive() -> Message:
                nonlocal size
                try:
                    async with asyncio.timeout(max(0, deadline - time.monotonic())):
                        message = await receive()
                except TimeoutError as error:
                    raise HTTPException(408, "Request upload timed out") from error
                size += len(message.get("body", b""))
                if size > 8 * 1024 * 1024:
                    raise HTTPException(413, "Request is too large")
                return message

            await application(scope, bounded_receive, safe_send)
            return
        if scope["method"] in {"POST", "PUT", "PATCH", "DELETE"}:
            size = 0
            try:
                async with asyncio.timeout(15):
                    while True:
                        message = await receive()
                        if message["type"] == "http.disconnect":
                            return
                        size += len(message.get("body", b""))
                        if size > (
                            8 * 1024 * 1024
                            if scope["path"].endswith("/transcriptions")
                            else MAX_REQUEST_BYTES
                        ):
                            await JSONResponse({"detail": "Request is too large"}, 413)(
                                scope, receive, safe_send
                            )
                            return
                        messages.append(message)
                        if not message.get("more_body", False):
                            break
            except TimeoutError:
                await JSONResponse({"detail": "Request upload timed out"}, 408)(
                    scope, receive, safe_send
                )
                return

        async def replay() -> Message:
            return messages.pop(0) if messages else await receive()

        await application(scope, replay, safe_send)
