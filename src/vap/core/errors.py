"""Maps exceptions to one JSON error shape. Every failed response has the form
{"error": {code, message, retryable, request_id}} plus a top-level "detail" kept for older clients.
Transient database trouble becomes a 503 with Retry-After."""

import re
from collections.abc import Mapping
from uuid import uuid4

import structlog
from fastapi import FastAPI, Request
from fastapi.encoders import jsonable_encoder
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from sqlalchemy.exc import DBAPIError, IntegrityError, InterfaceError, NoResultFound, OperationalError
from sqlalchemy.exc import TimeoutError as PoolTimeoutError
from starlette.exceptions import HTTPException as StarletteHTTPException

log = structlog.get_logger()

# seconds a client should wait before retrying a 503
RETRY_AFTER_S = "2"
RETRYABLE_SQLSTATES = {"40001", "40P01"}  # serialization failure, deadlock
BUSY_MESSAGE = "The service is temporarily busy. Please try again in a moment."
# HTTP status to short code; statuses not listed become 'error' or 'server_error'
_HTTP_CODES = {
    400: "bad_request", 401: "unauthorized", 403: "forbidden", 404: "not_found",
    405: "method_not_allowed", 409: "conflict", 422: "validation_error", 429: "rate_limited",
    502: "bad_gateway", 503: "service_unavailable",
}  # fmt: skip


def error_envelope(code: str, message: str, *, retryable: bool, request_id: str) -> dict[str, object]:
    """Build the error body shared by every failed response."""
    return {"error": {"code": code, "message": message, "retryable": retryable, "request_id": request_id}}


def sqlstate(exc: BaseException) -> str | None:
    """Postgres error code (SQLSTATE) attached to a database error, or None when there is none."""
    orig = getattr(exc, "orig", None)
    return getattr(orig, "pgcode", None) or getattr(orig, "sqlstate", None)


def is_transient(exc: BaseException) -> bool:
    """True for database failures that are safe to retry: lost connections, pool timeouts,
    deadlocks and serialization conflicts.
    """
    if isinstance(exc, OperationalError | InterfaceError | PoolTimeoutError):
        return True
    return isinstance(exc, DBAPIError) and sqlstate(exc) in RETRYABLE_SQLSTATES


def safe_request_id(raw: str | None) -> str:
    """The caller's request id if it is safe to log and echo, else a new one."""
    return raw if raw and re.fullmatch(r"[A-Za-z0-9._-]{1,64}", raw) else uuid4().hex


def _request_id(request: Request) -> str:
    """Return the request id bound by the middleware, else the caller's header, else a new id."""
    bound = structlog.contextvars.get_contextvars().get("request_id")
    return str(bound or safe_request_id(request.headers.get("x-request-id")))


def _respond(
    request: Request, status: int, code: str, message: str, *, retryable: bool = False,
    headers: Mapping[str, str] | None = None, detail: object = None,
) -> JSONResponse:  # fmt: skip
    # `detail` stays beside the envelope so existing clients keep reading it
    body = error_envelope(code, message, retryable=retryable, request_id=_request_id(request))
    return JSONResponse(
        {**body, "detail": message if detail is None else detail}, status_code=status, headers=headers
    )


def _integrity(exc: IntegrityError) -> tuple[int, str, str]:
    """Map a constraint violation to a status, a code and a user-safe message."""
    state, text = sqlstate(exc), str(exc.orig).lower()
    if state == "23503" or "foreign key" in text:
        return 409, "in_use", "This item is still in use by other records."
    if state == "23514" or "check constraint" in text:
        return 422, "invalid_value", "A value is outside the allowed range."
    return 409, "conflict", "This item conflicts with an existing record."


def register_error_handlers(app: FastAPI) -> None:
    """Install handlers that turn exceptions into the error shape.
    The catch-all logs the traceback and returns a generic 500.
    """
    @app.exception_handler(StarletteHTTPException)
    async def _http(request: Request, exc: StarletteHTTPException) -> JSONResponse:
        message = exc.detail if isinstance(exc.detail, str) else "Request failed"
        code = _HTTP_CODES.get(exc.status_code, "server_error" if exc.status_code >= 500 else "error")
        return _respond(
            request, exc.status_code, code, message, retryable=exc.status_code in (429, 503),
            headers=exc.headers, detail=exc.detail,
        )  # fmt: skip

    @app.exception_handler(RequestValidationError)
    async def _validation(request: Request, exc: RequestValidationError) -> JSONResponse:
        errors = exc.errors()
        message = "; ".join(
            f"{'.'.join(str(p) for p in e['loc'] if p != 'body')}: {e['msg']}" for e in errors
        )
        return _respond(
            request, 422, "validation_error", message or "Invalid request", detail=jsonable_encoder(errors)
        )

    @app.exception_handler(IntegrityError)
    async def _integrity_handler(request: Request, exc: IntegrityError) -> JSONResponse:
        if is_transient(exc):
            return _unavailable(request, exc)
        status, code, message = _integrity(exc)
        log.warning("db.integrity_error", sqlstate=sqlstate(exc), status=status)
        return _respond(request, status, code, message)

    @app.exception_handler(DBAPIError)
    async def _db(request: Request, exc: DBAPIError) -> JSONResponse:
        return _unavailable(request, exc) if is_transient(exc) else await _internal(request, exc)

    @app.exception_handler(PoolTimeoutError)
    async def _pool(request: Request, exc: PoolTimeoutError) -> JSONResponse:
        return _unavailable(request, exc)

    @app.exception_handler(NoResultFound)
    async def _no_result(request: Request, _exc: NoResultFound) -> JSONResponse:
        return _respond(request, 404, "not_found", "The requested item was not found.")

    @app.exception_handler(Exception)
    async def _internal(request: Request, exc: Exception) -> JSONResponse:
        # the client gets no exception text; the request id links the response to this log line
        log.error("http.unhandled", exc_info=exc)
        message = "Something went wrong on our side. Quote the request id if you contact support."
        return _respond(request, 500, "internal_error", message)


def _unavailable(request: Request, exc: BaseException) -> JSONResponse:
    """503 with Retry-After for transient database trouble. The message stays generic; details go to the
    log."""
    log.warning("db.unavailable", error=type(exc).__name__, sqlstate=sqlstate(exc))
    return _respond(
        request, 503, "service_unavailable", BUSY_MESSAGE, retryable=True,
        headers={"Retry-After": RETRY_AFTER_S},
    )  # fmt: skip
