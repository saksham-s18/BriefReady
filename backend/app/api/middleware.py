"""Request IDs, body size limits, rate limiting and safe error responses (pure ASGI)."""

import json
import logging
import math
import threading
import time
import uuid
from collections import OrderedDict, deque
from collections.abc import Callable, Collection

from starlette.types import ASGIApp, Message, Receive, Scope, Send

logger = logging.getLogger(__name__)


async def send_error(
    send: Send, scope: Scope, status: int, code: str, detail: str, headers: dict | None = None
) -> None:
    body = json.dumps(
        {"detail": detail, "code": code, "request_id": scope.get("state", {}).get("request_id")}
    ).encode()
    raw = [(b"content-type", b"application/json"), (b"content-length", str(len(body)).encode())]
    raw += [(k.encode(), v.encode()) for k, v in (headers or {}).items()]
    await send({"type": "http.response.start", "status": status, "headers": raw})
    await send({"type": "http.response.body", "body": body})


class RequestContextMiddleware:
    """Give every request a server-generated ID and turn unexpected errors into a plain 500."""

    def __init__(self, app: ASGIApp) -> None:
        self.app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return
        request_id = uuid.uuid4().hex
        scope.setdefault("state", {})["request_id"] = request_id
        started = False

        async def send_with_id(message: Message) -> None:
            nonlocal started
            if message["type"] == "http.response.start":
                started = True
                headers = [*message.get("headers", []), (b"x-request-id", request_id.encode())]
                message = {**message, "headers": headers}
            await send(message)

        try:
            await self.app(scope, receive, send_with_id)
        except Exception as error:
            # The type is enough to investigate; messages may contain client text or secrets.
            logger.error("request %s failed: %s", request_id, type(error).__name__)
            logger.debug("traceback for %s", request_id, exc_info=True)
            if started:
                raise
            await send_error(send_with_id, scope, 500, "internal_error", "Something went wrong.")


_CSP = (
    "default-src 'self'; img-src 'self' data:; object-src 'none'; base-uri 'self'; "
    "form-action 'self'; frame-ancestors 'none'"
)


class SecurityHeadersMiddleware:
    """Browser protections, plus caching that never leaves visitors on an old build."""

    def __init__(self, app: ASGIApp) -> None:
        self.app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return
        path = scope["path"]
        extra = [
            (b"x-content-type-options", b"nosniff"),
            (b"referrer-policy", b"no-referrer"),
        ]
        if path != "/docs":  # the API docs page loads its script from a CDN
            extra.append((b"content-security-policy", _CSP.encode()))

        async def send_with_headers(message: Message) -> None:
            if message["type"] == "http.response.start":
                if path.startswith("/assets/") and message["status"] == 200:
                    cache = b"public, max-age=31536000, immutable"
                else:
                    cache = b"no-store" if path.startswith("/api/") else b"no-cache"
                headers = [*message.get("headers", []), *extra, (b"cache-control", cache)]
                message = {**message, "headers": headers}
            await send(message)

        await self.app(scope, receive, send_with_headers)


class BodyLimitMiddleware:
    """Refuse large bodies, counting bytes so a missing or false Content-Length is no way in."""

    def __init__(self, app: ASGIApp, max_bytes: int) -> None:
        self.app, self.max_bytes = app, max_bytes

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http" or scope["method"] in ("GET", "HEAD", "OPTIONS"):
            await self.app(scope, receive, send)
            return
        chunks, size, more = [], 0, True
        while more:
            message = await receive()
            if message["type"] == "http.disconnect":
                return
            chunks.append(message.get("body", b""))
            size += len(chunks[-1])
            more = message.get("more_body", False)
            if size > self.max_bytes:
                detail = f"The request is larger than {self.max_bytes} bytes."
                await send_error(send, scope, 413, "body_too_large", detail)
                return
        body = b"".join(chunks)
        delivered = False

        async def replay() -> Message:
            nonlocal delivered
            if delivered:
                return await receive()
            delivered = True
            return {"type": "http.request", "body": body, "more_body": False}

        await self.app(scope, replay, send)


class RateLimitMiddleware:
    """Sliding-window limit per client address for creating analyses (process-local)."""

    MAX_CLIENTS = 10_000

    def __init__(
        self,
        app: ASGIApp,
        per_minute: int,
        trusted_proxies: Collection[str],
        clock: Callable[[], float] = time.monotonic,
    ) -> None:
        self.app, self.per_minute, self.clock = app, per_minute, clock
        self.trusted = frozenset(trusted_proxies)
        self.hits: OrderedDict[str, deque[float]] = OrderedDict()
        self.lock = threading.Lock()

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        limited = (
            scope["type"] == "http"
            and scope["method"] == "POST"
            and scope["path"].rstrip("/") == "/api/v1/analyses"
        )
        wait = self._wait(self._client(scope)) if limited else 0
        if wait:
            headers = {"retry-after": str(wait)}
            await send_error(send, scope, 429, "rate_limited", "Too many requests.", headers)
            return
        await self.app(scope, receive, send)

    def _client(self, scope: Scope) -> str:
        """The nearest address that is not a trusted proxy. Others can forge the header."""
        address = (scope.get("client") or ("unknown", 0))[0]
        any_proxy = "*" in self.trusted
        if not any_proxy and address not in self.trusted:
            return address
        forwarded = [
            part.strip()
            for name, value in scope["headers"]
            if name == b"x-forwarded-for"
            for part in value.decode("latin-1").split(",")
        ]
        return next((hop for hop in reversed(forwarded) if hop not in self.trusted), address)[:64]

    def _wait(self, client: str) -> int:
        now = self.clock()
        with self.lock:
            hits = self.hits.setdefault(client, deque())
            self.hits.move_to_end(client)
            while hits and hits[0] <= now - 60:
                hits.popleft()
            if len(hits) >= self.per_minute:
                return max(1, math.ceil(hits[0] + 60 - now))
            hits.append(now)
            while len(self.hits) > self.MAX_CLIENTS:
                self.hits.popitem(last=False)
        return 0
