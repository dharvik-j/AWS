"""Minimal framework-free HTTP layer shared by the Lambda handler and the local dev server."""

from __future__ import annotations

import json
import logging
import re
import time
import traceback
import uuid
from dataclasses import dataclass, field
from typing import Callable

from app.config import get_settings

log = logging.getLogger("jalrakshak")
MAX_BODY_BYTES = 16 * 1024


class ApiError(Exception):
    def __init__(self, status: int, code: str, message: str, details: list | None = None, headers: dict | None = None):
        super().__init__(message)
        self.status, self.code, self.message = status, code, message
        self.details = details or []
        self.headers = headers or {}


@dataclass
class Request:
    method: str
    path: str
    query: dict[str, str]
    headers: dict[str, str]
    body: bytes
    source_ip: str
    request_id: str = field(default_factory=lambda: uuid.uuid4().hex[:16])
    params: dict[str, str] = field(default_factory=dict)
    user: dict | None = None

    def json(self) -> dict:
        if len(self.body) > MAX_BODY_BYTES:
            raise ApiError(413, "PAYLOAD_TOO_LARGE", "Request body exceeds 16 KB.")
        if not self.body:
            return {}
        try:
            data = json.loads(self.body.decode("utf-8"))
        except (UnicodeDecodeError, json.JSONDecodeError):
            raise ApiError(400, "INVALID_JSON", "The request could not be read (invalid JSON).")
        if not isinstance(data, dict):
            raise ApiError(400, "VALIDATION_ERROR", "Request body must be a JSON object.")
        return data


@dataclass
class Response:
    status: int
    body: dict | list
    headers: dict[str, str] = field(default_factory=dict)


Handler = Callable[[Request], Response]


class Router:
    def __init__(self):
        self.routes: list[tuple[str, re.Pattern, Handler]] = []

    def add(self, method: str, pattern: str, handler: Handler) -> None:
        regex = "^" + re.sub(r"\{(\w+)\}", r"(?P<\1>[^/]+)", pattern) + "/?$"
        self.routes.append((method, re.compile(regex), handler))

    def route(self, method: str, pattern: str):
        def deco(fn: Handler) -> Handler:
            self.add(method, pattern, fn)
            return fn
        return deco

    def dispatch(self, req: Request) -> Response:
        start = time.perf_counter()
        try:
            if req.method == "OPTIONS":
                resp = Response(204, {})
            else:
                resp = self._match(req)(req)
        except ApiError as err:
            resp = Response(err.status, {"error": {"code": err.code, "message": err.message,
                                                   "details": err.details, "requestId": req.request_id}}, err.headers)
        except Exception:  # noqa: BLE001 - last-resort error boundary
            log.error(json.dumps({"requestId": req.request_id, "error": traceback.format_exc()[-2000:]}))
            resp = Response(500, {"error": {"code": "INTERNAL", "message": "Something went wrong on our side. Please try again in a moment.",
                                            "details": [], "requestId": req.request_id}})
        resp.headers["X-Request-Id"] = req.request_id
        resp.headers["Content-Type"] = "application/json"
        resp.headers["Cache-Control"] = "no-store"
        if get_settings().add_cors_headers:
            resp.headers.update(cors_headers(req.headers.get("origin", "")))
        log.info(json.dumps({"requestId": req.request_id, "method": req.method, "path": req.path,
                             "status": resp.status, "ms": round((time.perf_counter() - start) * 1000, 1)}))
        return resp

    def _match(self, req: Request) -> Handler:
        path_found = False
        for method, regex, handler in self.routes:
            m = regex.match(req.path)
            if m:
                path_found = True
                if method == req.method:
                    req.params = m.groupdict()
                    return handler
        if path_found:
            raise ApiError(405, "METHOD_NOT_ALLOWED", f"{req.method} is not allowed on {req.path}.")
        raise ApiError(404, "NOT_FOUND", f"No route for {req.path}.")


def cors_headers(origin: str) -> dict[str, str]:
    allowed = get_settings().allowed_origins
    if origin and (origin in allowed or "*" in allowed):
        return {
            "Access-Control-Allow-Origin": origin,
            "Access-Control-Allow-Methods": "GET,POST,PATCH,DELETE,OPTIONS",
            "Access-Control-Allow-Headers": "content-type,authorization",
            "Access-Control-Expose-Headers": "x-request-id,retry-after",
            "Access-Control-Max-Age": "600",
            "Vary": "Origin",
        }
    return {}
