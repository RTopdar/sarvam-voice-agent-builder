"""Per-request middleware: assigns a request id, puts it and the route into the logs, optionally opens a
Langfuse span, and logs one line per request."""

import time

import structlog
from starlette.middleware.base import BaseHTTPMiddleware, RequestResponseEndpoint
from starlette.requests import Request
from starlette.responses import Response

from vap.core.errors import safe_request_id

log = structlog.get_logger()
# health and API-doc routes are left out of Langfuse tracing
_UNTRACED = {"/health", "/docs", "/openapi.json", "/redoc"}


class RequestContextMiddleware(BaseHTTPMiddleware):
    """Binds request_id to logs, logs each request, and opens a Langfuse span per request."""

    async def dispatch(self, request: Request, call_next: RequestResponseEndpoint) -> Response:
        # a caller may send its own id; it is echoed back so client and server logs can be matched
        request_id = safe_request_id(request.headers.get("x-request-id"))
        structlog.contextvars.clear_contextvars()
        structlog.contextvars.bind_contextvars(
            request_id=request_id, method=request.method, path=request.url.path
        )
        langfuse = getattr(request.app.state, "langfuse", None)
        start = time.perf_counter()
        if langfuse is None or request.url.path in _UNTRACED:
            response = await call_next(request)
        else:
            with langfuse.start_as_current_observation(
                name=f"{request.method} {request.url.path}", as_type="span"
            ) as span:
                structlog.contextvars.bind_contextvars(langfuse_trace_id=span.trace_id)
                response = await call_next(request)
                span.update(metadata={"status_code": response.status_code, "request_id": request_id})
        response.headers["x-request-id"] = request_id
        log.info(
            "http.request",
            status=response.status_code,
            duration_ms=round((time.perf_counter() - start) * 1000, 1),
        )
        return response
