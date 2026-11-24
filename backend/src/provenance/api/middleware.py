"""ASGI middleware: request IDs, structured access logs and a request body size limit."""
from __future__ import annotations

import json
import logging
import time
import uuid

logger = logging.getLogger("provenance.http")


class RequestContextMiddleware:
    """Adds an X-Request-ID header, logs one line per request and rejects oversized bodies.

    The body limit is checked against Content-Length up front and against the bytes actually
    received, so chunked uploads cannot bypass it.
    """

    def __init__(self, app, max_body_bytes: int):
        self.app = app
        self.max_body_bytes = max_body_bytes

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return

        headers = dict(scope.get("headers") or [])
        request_id = headers.get(b"x-request-id", b"").decode("latin-1")[:64] or uuid.uuid4().hex[:16]
        start = time.perf_counter()
        status_holder = {"code": 500}

        rejected = False

        async def send_wrapper(message):
            if rejected:
                return  # a 413 was already sent; drop the app's own response
            if message["type"] == "http.response.start":
                status_holder["code"] = message["status"]
                message.setdefault("headers", [])
                message["headers"] = list(message["headers"]) + [(b"x-request-id", request_id.encode())]
            await send(message)

        declared = headers.get(b"content-length")
        if declared is not None and declared.isdigit() and int(declared) > self.max_body_bytes:
            await self._reject(send_wrapper)
            self._log(scope, status_holder["code"], start, request_id)
            return

        received = 0

        async def receive_wrapper():
            nonlocal received, rejected
            if rejected:
                return {"type": "http.disconnect"}
            message = await receive()
            if message["type"] == "http.request":
                received += len(message.get("body", b""))
                if received > self.max_body_bytes:
                    # Answer 413 now and make the app see a disconnected client.
                    await self._reject(send_wrapper)
                    rejected = True
                    return {"type": "http.disconnect"}
            return message

        try:
            await self.app(scope, receive_wrapper, send_wrapper)
        except Exception:
            if not rejected:
                raise
        finally:
            self._log(scope, status_holder["code"], start, request_id)

    async def _reject(self, send):
        body = json.dumps({"detail": f"Request body exceeds {self.max_body_bytes} bytes."}).encode()
        await send({
            "type": "http.response.start",
            "status": 413,
            "headers": [(b"content-type", b"application/json"), (b"content-length", str(len(body)).encode())],
        })
        await send({"type": "http.response.body", "body": body})

    @staticmethod
    def _log(scope, status: int, start: float, request_id: str) -> None:
        path = scope.get("path", "")
        if not path.startswith("/api/"):
            return  # static assets would drown the log
        logger.info(
            "%s %s %s",
            scope.get("method"),
            path,
            status,
            extra={
                "request_id": request_id,
                "method": scope.get("method"),
                "path": path,
                "status": status,
                "duration_ms": round((time.perf_counter() - start) * 1000, 1),
            },
        )


class BasicAuthMiddleware:
    """Optional HTTP Basic auth for the whole app (PROVENANCE_BASIC_AUTH="user:password").

    Meant for putting a demo deployment behind a shared password. /api/health stays open so
    hosting platforms can probe it.
    """

    OPEN_PATHS = ("/api/health",)

    def __init__(self, app, credentials: str | None):
        self.app = app
        self.expected = None
        if credentials and ":" in credentials:
            import base64

            self.expected = base64.b64encode(credentials.encode()).decode()

    async def __call__(self, scope, receive, send):
        if self.expected is None or scope["type"] != "http" or scope.get("path") in self.OPEN_PATHS:
            await self.app(scope, receive, send)
            return
        import hmac

        header = dict(scope.get("headers") or []).get(b"authorization", b"").decode("latin-1")
        scheme, _, token = header.partition(" ")
        if scheme.lower() == "basic" and hmac.compare_digest(token.strip(), self.expected):
            await self.app(scope, receive, send)
            return
        body = b'{"detail": "Authentication required."}'
        await send({
            "type": "http.response.start",
            "status": 401,
            "headers": [
                (b"content-type", b"application/json"),
                (b"content-length", str(len(body)).encode()),
                (b"www-authenticate", b'Basic realm="PROVENANCE"'),
            ],
        })
        await send({"type": "http.response.body", "body": body})
