"""Request correlation, access logging, safety limits, and HTTP instrumentation."""

import re
from collections.abc import Awaitable, Callable
from time import perf_counter
from uuid import uuid4

import structlog
from fastapi import Request, Response, status
from fastapi.responses import JSONResponse
from structlog.contextvars import bind_contextvars, clear_contextvars

from fitness_coach.api.schemas import ErrorResponse
from fitness_coach.observability.metrics import OperationalMetrics

REQUEST_ID_HEADER = "X-Request-ID"
_VALID_REQUEST_ID = re.compile(r"^[A-Za-z0-9._-]{1,128}$")
CallNext = Callable[[Request], Awaitable[Response]]


def _request_id(request: Request) -> str:
    supplied = request.headers.get(REQUEST_ID_HEADER)
    if supplied is not None and _VALID_REQUEST_ID.fullmatch(supplied):
        return supplied
    return uuid4().hex


def _payload_too_large(max_request_bytes: int) -> JSONResponse:
    body = ErrorResponse(
        code="payload_too_large",
        detail=f"request body exceeds {max_request_bytes} bytes",
    )
    return JSONResponse(
        status_code=status.HTTP_413_CONTENT_TOO_LARGE,
        content=body.model_dump(mode="json"),
    )


async def observe_request(
    request: Request,
    call_next: CallNext,
    *,
    metrics: OperationalMetrics,
    max_request_bytes: int,
    slow_request_ms: float,
) -> Response:
    """Instrument one request while avoiding sensitive payload logging."""

    request_id = _request_id(request)
    clear_contextvars()
    bind_contextvars(request_id=request_id)
    metrics.request_started()
    started = perf_counter()
    response: Response | None = None
    status_code = status.HTTP_500_INTERNAL_SERVER_ERROR
    logger = structlog.get_logger("fitness_coach.api")
    try:
        content_length = request.headers.get("content-length")
        if content_length is not None and int(content_length) > max_request_bytes:
            response = _payload_too_large(max_request_bytes)
        else:
            response = await call_next(request)
        status_code = response.status_code
        return response
    except Exception:
        logger.exception(
            "http_request_failed",
            method=request.method,
            path=request.url.path,
        )
        raise
    finally:
        duration_ms = (perf_counter() - started) * 1000
        metrics.request_finished(status_code=status_code, duration_ms=duration_ms)
        log = logger.warning if duration_ms >= slow_request_ms else logger.info
        log(
            "http_request_completed",
            method=request.method,
            path=request.url.path,
            status_code=status_code,
            duration_ms=round(duration_ms, 3),
        )
        if response is not None:
            response.headers[REQUEST_ID_HEADER] = request_id
            response.headers["X-Content-Type-Options"] = "nosniff"
            response.headers["X-Frame-Options"] = "DENY"
        clear_contextvars()
