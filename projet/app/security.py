"""Protection des routes métier avant lecture du corps de la requête."""
import asyncio
from collections import Counter, OrderedDict, deque
from dataclasses import dataclass, field
import hmac
import math
import os
from threading import Lock
from time import monotonic

from fastapi import HTTPException
from starlette.datastructures import Headers, MutableHeaders
from starlette.responses import JSONResponse

MAX_UPLOAD = 30 * 1024 * 1024
MAX_THUMBNAIL = 5 * 1024 * 1024
MAX_REQUEST = MAX_UPLOAD + MAX_THUMBNAIL + 64 * 1024
MAX_JSON_REQUEST = 8192
WINDOW = 60
MAX_FAILURES = 5
MAX_CALLS = 60
MAX_CLIENTS = 1024
BODY_TIMEOUT = 60
CSP = ("default-src 'self'; object-src 'none'; base-uri 'none'; frame-ancestors 'none'; "
       "form-action 'self'; media-src 'self' blob:; img-src 'self' data:")


@dataclass
class Attempts:
    failures: deque = field(default_factory=deque)
    calls: deque = field(default_factory=deque)


class AccessControl:
    def __init__(self):
        self.lock = Lock()
        self.clients = OrderedDict()
        self.counts = Counter()

    def snapshot(self):
        with self.lock:
            return dict(self.counts)

    def authorize(self, address, headers):
        expected = os.getenv("APP_API_KEY", "")
        if len(expected) < 16:
            raise HTTPException(503, "Clé serveur absente ou trop courte.")
        values = headers.getlist("authorization")
        scheme, _, token = values[0].partition(" ") if len(values) == 1 else ("", "", "")
        valid = scheme.lower() == "bearer" and hmac.compare_digest(token.encode(), expected.encode())
        with self.lock:
            now = monotonic()
            if address not in self.clients and len(self.clients) >= MAX_CLIENTS:
                self.clients.popitem(last=False)
            attempts = self.clients.setdefault(address, Attempts())
            self.clients.move_to_end(address)
            for queue in (attempts.calls, attempts.failures):
                while queue and now - queue[0] >= WINDOW:
                    queue.popleft()
            queue = attempts.calls if valid else attempts.failures
            limit = MAX_CALLS if valid else MAX_FAILURES
            if len(queue) >= limit:
                self.counts["limites"] += 1
                retry = max(1, math.ceil(WINDOW - (now - queue[0])))
                raise HTTPException(429, "Limite atteinte. Réessayez dans quelques instants.",
                                    headers={"Retry-After": str(retry)})
            queue.append(now)
            if not valid:
                self.counts["acces_refuses"] += 1
                raise HTTPException(401, "Clé d’accès invalide.", headers={"WWW-Authenticate": "Bearer"})

    def rejected_body(self):
        with self.lock:
            self.counts["corps_refuses"] += 1


def body_length(headers, path):
    lengths = headers.getlist("content-length")
    if not lengths:
        raise HTTPException(411, "Longueur de la requête requise.")
    value = lengths[0]
    if len(lengths) != 1 or len(value) > 10 or not value.isascii() or not value.isdecimal():
        raise HTTPException(400, "Longueur de requête invalide.")
    if "transfer-encoding" in headers:
        raise HTTPException(400, "Encodage de transfert incompatible.")
    size = int(value)
    upload = path == "/api/analyser"
    if size > (MAX_REQUEST if upload else MAX_JSON_REQUEST):
        raise HTTPException(413, "Taille maximale dépassée.")
    content_types = headers.getlist("content-type")
    expected = "multipart/form-data" if upload else "application/json"
    if len(content_types) != 1 or content_types[0].split(";")[0].strip().lower() != expected:
        raise HTTPException(415, "Format de requête non accepté.")
    return size


def validate_origin(headers, scheme):
    origins = headers.getlist("origin")
    if (headers.get("sec-fetch-site") == "cross-site"
            or origins and origins != [f"{scheme}://{headers.get('host', '')}"]):
        raise HTTPException(403, "Origine de requête refusée.")


class SecurityMiddleware:
    def __init__(self, app, control):
        self.app = app
        self.control = control

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http":
            return await self.app(scope, receive, send)
        path = scope["path"]
        api = path.startswith("/api/")

        async def secured_send(message):
            if message["type"] == "http.response.start":
                headers = MutableHeaders(scope=message)
                headers["X-Content-Type-Options"] = "nosniff"
                headers["Referrer-Policy"] = "no-referrer"
                headers["X-Frame-Options"] = "DENY"
                headers["Cross-Origin-Resource-Policy"] = "same-origin"
                headers["Permissions-Policy"] = "camera=(), microphone=(), geolocation=()"
                if api:
                    headers["Cache-Control"] = "no-store"
                if path == "/":
                    headers["Content-Security-Policy"] = CSP
            await send(message)

        if api:
            headers = Headers(scope=scope)
            try:
                validate_origin(headers, scope["scheme"])
                self.control.authorize((scope.get("client") or ("unknown",))[0], headers)
                if scope["method"] == "POST":
                    size = body_length(headers, path)
                    receive = self.limited_receive(receive, size)
            except HTTPException as error:
                if error.status_code in (400, 411, 413, 415):
                    self.control.rejected_body()
                response = JSONResponse({"detail": error.detail}, error.status_code, headers=error.headers)
                return await response(scope, receive, secured_send)
        await self.app(scope, receive, secured_send)

    def limited_receive(self, receive, size):
        remaining = size
        loop = asyncio.get_running_loop()
        deadline = loop.time() + BODY_TIMEOUT

        async def read():
            nonlocal remaining
            try:
                if loop.time() >= deadline:
                    raise TimeoutError
                async with asyncio.timeout_at(deadline):
                    message = await receive()
            except TimeoutError as exc:
                self.control.rejected_body()
                raise HTTPException(408, "Délai de réception dépassé.") from exc
            if message["type"] == "http.request":
                remaining -= len(message.get("body", b""))
                if remaining < 0 or (not message.get("more_body") and remaining):
                    self.control.rejected_body()
                    raise HTTPException(413 if remaining < 0 else 400, "Longueur réelle incohérente.")
            return message

        return read
