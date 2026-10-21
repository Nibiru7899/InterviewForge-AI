"""Local, allowlisted HTTP observations; never log request or exception content."""

import json
import logging
import time
import uuid

from sqlalchemy.exc import SQLAlchemyError
from starlette.requests import ClientDisconnect
from starlette.responses import JSONResponse
from starlette.types import ASGIApp, Message, Receive, Scope, Send

logger = logging.getLogger("uvicorn.error")


class RequestObservation:
    def __init__(self, app: ASGIApp) -> None:
        self.app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return
        started = time.monotonic()
        request_id = uuid.uuid4().hex
        status = 500
        response_started = False
        failure = None

        async def observed_send(message: Message) -> None:
            nonlocal status, response_started
            if message["type"] == "http.response.start":
                status = message["status"]
                response_started = True
                message = {
                    **message,
                    "headers": [
                        *message.get("headers", []),
                        (b"x-request-id", request_id.encode()),
                    ],
                }
            await send(message)

        try:
            await self.app(scope, receive, observed_send)
        except ClientDisconnect:
            status, failure = 499, "client_disconnected"
            raise
        except Exception as error:
            failure = "database_failure" if isinstance(error, SQLAlchemyError) else "internal_error"
            if response_started:
                # A partial response cannot safely be replaced; omit exception content.
                raise RuntimeError("Response interrupted") from None
            await JSONResponse(
                {"detail": "Request could not be completed"},
                status_code=500,
                headers={"Cache-Control": "no-store", "X-Content-Type-Options": "nosniff"},
            )(scope, receive, observed_send)
        finally:
            route = getattr(scope.get("route"), "path", "unmatched")
            method = scope.get("method", "")
            logger.info(
                json.dumps(
                    {
                        "event": "http_request",
                        "request_id": request_id,
                        "route": route,
                        "method": method
                        if method in {"GET", "POST", "PUT", "PATCH", "DELETE", "HEAD", "OPTIONS"}
                        else "OTHER",
                        "status": status,
                        "duration_ms": round((time.monotonic() - started) * 1000, 3),
                        "failure": failure,
                    }
                )
            )
