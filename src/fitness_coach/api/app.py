"""FastAPI routes that adapt HTTP requests to application use cases."""

import re
from collections.abc import Mapping
from dataclasses import asdict
from pathlib import Path
from typing import Annotated, cast

from fastapi import (
    Depends,
    FastAPI,
    Request,
    Response,
    WebSocket,
    WebSocketDisconnect,
    status,
)
from fastapi.responses import FileResponse, JSONResponse, PlainTextResponse
from fastapi.staticfiles import StaticFiles
from starlette.middleware.trustedhost import TrustedHostMiddleware

from fitness_coach import __version__
from fitness_coach.api.schemas import (
    AnalysisResponse,
    ErrorResponse,
    ExerciseResponse,
    FinishSessionRequest,
    GrantSessionAccessRequest,
    HealthResponse,
    MetricsResponse,
    PoseFrameRequest,
    ReadinessResponse,
    SessionRecordResponse,
    SessionSummaryResponse,
    StartSessionRequest,
    analysis_response,
    exercise_response,
    session_record_response,
    session_summary_response,
)
from fitness_coach.application import (
    ActiveSessionNotFoundError,
    ApplicationContainer,
    FitnessCoachService,
    InvalidFrameError,
    SessionAlreadyExistsError,
    build_application,
)
from fitness_coach.domain import PoseFrame
from fitness_coach.exercises import UnknownExerciseError
from fitness_coach.observability import OperationalMetrics
from fitness_coach.observability.middleware import CallNext, observe_request
from fitness_coach.production.auth import (
    AuthenticationError,
    AuthenticationRateLimiter,
    AuthorizationError,
    Permission,
    Principal,
    Role,
)
from fitness_coach.production.leases import SessionOwnershipError
from fitness_coach.production.monitoring import (
    AlertRule,
    AlertSeverity,
    DataQualityMonitor,
    DataQualitySample,
    DriftMonitor,
    DriftReference,
    ProductionCounters,
    evaluate_alerts,
)
from fitness_coach.sessions import (
    DuplicateSessionError,
    SessionError,
    SessionNotFoundError,
)

WEB_DIRECTORY = Path(__file__).resolve().parent.parent / "web"
SESSION_PATH = re.compile(r"^/v1/(?:sessions|history)/([^/]+)")
PUBLIC_PATHS = frozenset(
    {
        "/",
        "/review",
        "/favicon.ico",
        "/health/live",
        "/health/ready",
        "/openapi.json",
    }
)
ALERT_RULES = (
    AlertRule(
        rule_id="abstention-rate-high",
        metric="abstention_rate",
        threshold=0.25,
        severity=AlertSeverity.WARNING,
    ),
    AlertRule(
        rule_id="tracking-failure-rate-high",
        metric="tracking_failure_rate",
        threshold=0.10,
        severity=AlertSeverity.WARNING,
    ),
)


def _service(request: Request) -> FitnessCoachService:
    return cast(FitnessCoachService, request.app.state.service)


ServiceDependency = Annotated[FitnessCoachService, Depends(_service)]


def _metrics(request: Request) -> OperationalMetrics:
    return cast(OperationalMetrics, request.app.state.metrics)


MetricsDependency = Annotated[OperationalMetrics, Depends(_metrics)]


def _principal(request: Request) -> Principal:
    return cast(Principal, request.state.principal)


PrincipalDependency = Annotated[Principal, Depends(_principal)]


def _error(status_code: int, code: str, error: Exception) -> JSONResponse:
    content = ErrorResponse(code=code, detail=str(error)).model_dump(mode="json")
    return JSONResponse(status_code=status_code, content=content)


async def _not_found_handler(_: Request, error: Exception) -> JSONResponse:
    return _error(status.HTTP_404_NOT_FOUND, "not_found", error)


async def _conflict_handler(_: Request, error: Exception) -> JSONResponse:
    return _error(status.HTTP_409_CONFLICT, "conflict", error)


def create_app(container: ApplicationContainer | None = None) -> FastAPI:
    """Create a fully composed versioned HTTP application."""

    resolved = container or build_application()
    app = FastAPI(
        title="AI Fitness Coach API",
        version=__version__,
        description="Real-time pose analysis, coaching, and performance sessions.",
    )
    app.state.service = resolved.service
    app.state.settings = resolved.settings
    app.state.metrics = OperationalMetrics()
    app.state.production_counters = ProductionCounters()
    app.state.data_quality = DataQualityMonitor()
    app.state.drift_monitor = _build_drift_monitor(resolved.settings.drift_reference)
    app.state.authenticator = resolved.authenticator
    app.state.access_store = resolved.access_store
    app.state.auth_rate_limiter = AuthenticationRateLimiter()
    app.mount("/assets", StaticFiles(directory=WEB_DIRECTORY), name="web-assets")
    app.add_middleware(
        TrustedHostMiddleware, allowed_hosts=list(resolved.settings.allowed_hosts)
    )

    @app.middleware("http")
    async def security_middleware(request: Request, call_next: CallNext) -> Response:
        response = await _authorize_http(request, call_next)
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["Referrer-Policy"] = "no-referrer"
        response.headers["Permissions-Policy"] = "camera=(self)"
        response.headers["Content-Security-Policy"] = (
            "default-src 'self'; script-src 'self' https://cdn.jsdelivr.net "
            "https://unpkg.com; connect-src 'self' https://cdn.jsdelivr.net "
            "https://unpkg.com; img-src 'self' data:; style-src 'self'"
        )
        if resolved.settings.security_https_only:
            response.headers["Strict-Transport-Security"] = (
                "max-age=31536000; includeSubDomains"
            )
        return response

    async def _authorize_http(request: Request, call_next: CallNext) -> Response:
        path = request.url.path
        if path in PUBLIC_PATHS or path.startswith(("/assets/", "/docs", "/redoc")):
            request.state.principal = Principal(
                subject_id="anonymous",
                tenant_id="public",
                credential_id="none",
                roles=frozenset(),
            )
            return await call_next(request)
        caller = request.client.host if request.client else "unknown"
        limiter = cast(AuthenticationRateLimiter, app.state.auth_rate_limiter)
        if not limiter.allow(caller):
            return _security_error(429, "authentication_rate_limited")
        try:
            principal = resolved.authenticator.authenticate(
                request.headers.get("Authorization")
            )
            principal.require(_permission_for(request.method, path))
            match = SESSION_PATH.match(path)
            if match is not None:
                resolved.access_store.authorize(match.group(1), principal)
        except AuthenticationError:
            limiter.failed(caller)
            cast(ProductionCounters, app.state.production_counters).increment(
                "authentication_failures_total"
            )
            return _security_error(401, "authentication_failed")
        except AuthorizationError:
            cast(ProductionCounters, app.state.production_counters).increment(
                "authorization_denials_total"
            )
            return _security_error(403, "authorization_denied")
        request.state.principal = principal
        return await call_next(request)

    @app.middleware("http")
    async def operational_middleware(request: Request, call_next: CallNext) -> Response:
        response = await observe_request(
            request,
            call_next,
            metrics=cast(OperationalMetrics, app.state.metrics),
            max_request_bytes=resolved.settings.api_max_request_bytes,
            slow_request_ms=resolved.settings.api_slow_request_ms,
        )
        snapshot = cast(OperationalMetrics, app.state.metrics).snapshot()
        counters = cast(ProductionCounters, app.state.production_counters)
        counters.increment("http_requests_total")
        counters.increment(f"http_responses_{response.status_code // 100}xx_total")
        counters.gauge("http_duration_average_ms", snapshot.average_duration_ms)
        quality = cast(DataQualityMonitor, app.state.data_quality).snapshot()
        counters.gauge("tracking_failure_rate", quality.tracking_failure_rate)
        return response

    for not_found_type in (
        UnknownExerciseError,
        ActiveSessionNotFoundError,
        SessionNotFoundError,
    ):
        app.add_exception_handler(not_found_type, _not_found_handler)
    for conflict_type in (
        SessionAlreadyExistsError,
        DuplicateSessionError,
        SessionError,
        InvalidFrameError,
        SessionOwnershipError,
    ):
        app.add_exception_handler(conflict_type, _conflict_handler)

    @app.get("/", include_in_schema=False)
    def workout_home() -> FileResponse:
        return FileResponse(WEB_DIRECTORY / "index.html")

    @app.get("/review", include_in_schema=False)
    def review_dashboard() -> FileResponse:
        return FileResponse(WEB_DIRECTORY / "review.html")

    @app.get("/favicon.ico", include_in_schema=False, status_code=204)
    def favicon() -> Response:
        return Response(status_code=status.HTTP_204_NO_CONTENT)

    @app.get("/health/live", response_model=HealthResponse, tags=["health"])
    def live() -> HealthResponse:
        return HealthResponse(
            service=resolved.settings.service_name, version=__version__
        )

    @app.get("/health/ready", response_model=ReadinessResponse, tags=["health"])
    def ready(service: ServiceDependency) -> ReadinessResponse:
        catalog = service.catalog()
        return ReadinessResponse(
            service=resolved.settings.service_name,
            version=__version__,
            exercises_registered=len(catalog),
        )

    @app.get("/internal/metrics", response_model=MetricsResponse, tags=["operations"])
    def operational_metrics(metrics: MetricsDependency) -> MetricsResponse:
        snapshot = metrics.snapshot()
        return MetricsResponse(
            requests_total=snapshot.requests_total,
            requests_in_flight=snapshot.requests_in_flight,
            average_duration_ms=snapshot.average_duration_ms,
            maximum_duration_ms=snapshot.maximum_duration_ms,
            responses_by_status=dict(snapshot.responses_by_status),
        )

    @app.get("/internal/metrics/prometheus", tags=["operations"])
    def prometheus_metrics() -> PlainTextResponse:
        return PlainTextResponse(
            cast(ProductionCounters, app.state.production_counters).prometheus(),
            media_type="text/plain; version=0.0.4",
        )

    @app.get("/internal/dashboard", tags=["operations"])
    def dashboard(metrics: MetricsDependency) -> dict[str, object]:
        http = metrics.snapshot()
        quality = cast(DataQualityMonitor, app.state.data_quality).snapshot()
        drift_monitor = cast(DriftMonitor | None, app.state.drift_monitor)
        alerts = evaluate_alerts(
            {
                "abstention_rate": quality.abstention_rate,
                "tracking_failure_rate": quality.tracking_failure_rate,
            },
            ALERT_RULES,
        )
        return {
            "node_id": resolved.settings.node_id,
            "storage_backend": resolved.settings.storage_backend.value,
            "http": {
                "requests_total": http.requests_total,
                "requests_in_flight": http.requests_in_flight,
                "average_duration_ms": http.average_duration_ms,
                "maximum_duration_ms": http.maximum_duration_ms,
                "responses_by_status": dict(http.responses_by_status),
            },
            "data_quality": asdict(quality),
            "drift": (
                {"status": "not_configured"}
                if drift_monitor is None
                else {"status": "monitoring", **asdict(drift_monitor.report())}
            ),
            "alerts": [asdict(item) for item in alerts],
            "model_registry_configured": resolved.model_registry is not None,
        }

    @app.get(
        "/v1/exercises",
        response_model=tuple[ExerciseResponse, ...],
        tags=["exercises"],
    )
    def catalog(service: ServiceDependency) -> tuple[ExerciseResponse, ...]:
        return tuple(
            exercise_response(item, resolved.content.get(item.exercise_id))
            for item in service.catalog()
        )

    @app.post(
        "/v1/exercises/{exercise_id}/sessions",
        response_model=SessionSummaryResponse,
        status_code=status.HTTP_201_CREATED,
        responses={404: {"model": ErrorResponse}, 409: {"model": ErrorResponse}},
        tags=["sessions"],
    )
    def start_session(
        exercise_id: str,
        body: StartSessionRequest,
        service: ServiceDependency,
        principal: PrincipalDependency,
    ) -> SessionSummaryResponse:
        summary = service.start_session(
            exercise_id=exercise_id,
            session_id=body.session_id,
            started_at_ms=body.started_at_ms,
        )
        resolved.access_store.register(body.session_id, principal)
        return session_summary_response(summary)

    @app.post(
        "/v1/sessions/{session_id}/frames",
        response_model=AnalysisResponse,
        responses={404: {"model": ErrorResponse}, 409: {"model": ErrorResponse}},
        tags=["analysis"],
    )
    def analyze_frame(
        session_id: str,
        body: PoseFrameRequest,
        service: ServiceDependency,
    ) -> AnalysisResponse:
        frame = body.to_domain()
        result = service.analyze(session_id, frame)
        _observe_quality(app, frame, result.abstention_reason is not None)
        return analysis_response(result)

    @app.websocket("/v1/sessions/{session_id}/stream")
    async def analyze_stream(websocket: WebSocket, session_id: str) -> None:
        try:
            authorization = websocket.headers.get("Authorization")
            if resolved.authenticator.enabled and authorization is None:
                await websocket.accept()
                message = await websocket.receive_json()
                token = message.get("token") if isinstance(message, dict) else None
                authorization = None if token is None else f"Bearer {token}"
            else:
                await websocket.accept()
            principal = resolved.authenticator.authenticate(authorization)
            principal.require(Permission.SESSION_WRITE)
            resolved.access_store.authorize(session_id, principal)
        except (AuthenticationError, AuthorizationError):
            await websocket.close(code=1008, reason="authentication denied")
            return
        try:
            while True:
                body = PoseFrameRequest.model_validate(await websocket.receive_json())
                frame = body.to_domain()
                result = resolved.service.analyze(session_id, frame)
                _observe_quality(app, frame, result.abstention_reason is not None)
                await websocket.send_json(
                    analysis_response(result).model_dump(mode="json")
                )
        except WebSocketDisconnect:
            return
        except Exception as error:
            await websocket.send_json(
                {"code": "stream_error", "detail": str(error)}
            )
            await websocket.close(code=1011)

    @app.get(
        "/v1/sessions/{session_id}/snapshot",
        response_model=SessionSummaryResponse,
        responses={404: {"model": ErrorResponse}},
        tags=["sessions"],
    )
    def session_snapshot(
        session_id: str, service: ServiceDependency
    ) -> SessionSummaryResponse:
        return session_summary_response(service.session_snapshot(session_id))

    @app.post(
        "/v1/sessions/{session_id}/finish",
        response_model=SessionRecordResponse,
        responses={404: {"model": ErrorResponse}, 409: {"model": ErrorResponse}},
        tags=["sessions"],
    )
    def finish_session(
        session_id: str,
        body: FinishSessionRequest,
        service: ServiceDependency,
    ) -> SessionRecordResponse:
        return session_record_response(
            service.finish_session(session_id, ended_at_ms=body.ended_at_ms)
        )

    @app.delete(
        "/v1/sessions/{session_id}",
        status_code=status.HTTP_204_NO_CONTENT,
        responses={404: {"model": ErrorResponse}},
        tags=["sessions"],
    )
    def abort_session(session_id: str, service: ServiceDependency) -> Response:
        service.abort_session(session_id)
        return Response(status_code=status.HTTP_204_NO_CONTENT)

    @app.post(
        "/v1/sessions/{session_id}/access",
        status_code=status.HTTP_204_NO_CONTENT,
        tags=["sessions"],
    )
    def grant_session_access(
        session_id: str,
        body: GrantSessionAccessRequest,
        principal: PrincipalDependency,
    ) -> Response:
        resolved.access_store.grant(
            session_id, principal.tenant_id, body.subject_id
        )
        return Response(status_code=status.HTTP_204_NO_CONTENT)

    @app.get(
        "/v1/history",
        response_model=tuple[SessionRecordResponse, ...],
        tags=["history"],
    )
    def history(
        service: ServiceDependency,
        principal: PrincipalDependency,
        exercise_id: str | None = None,
    ) -> tuple[SessionRecordResponse, ...]:
        return tuple(
            session_record_response(item)
            for item in service.history(exercise_id=exercise_id)
            if Role.ADMIN in principal.roles
            or resolved.access_store.can_access(item.summary.session_id, principal)
        )

    @app.get(
        "/v1/history/{session_id}",
        response_model=SessionRecordResponse,
        responses={404: {"model": ErrorResponse}},
        tags=["history"],
    )
    def completed_session(
        session_id: str, service: ServiceDependency
    ) -> SessionRecordResponse:
        return session_record_response(service.get_session(session_id))

    @app.delete(
        "/v1/history/{session_id}",
        status_code=status.HTTP_204_NO_CONTENT,
        tags=["history"],
    )
    def delete_completed_session(
        session_id: str, service: ServiceDependency
    ) -> Response:
        service.delete_session_data(session_id)
        resolved.access_store.delete(session_id)
        return Response(status_code=status.HTTP_204_NO_CONTENT)

    return app


def _permission_for(method: str, path: str) -> Permission:
    if path.startswith("/internal/"):
        return Permission.OPERATIONS_READ
    if path == "/v1/exercises":
        return Permission.EXERCISE_READ
    if method == "GET":
        return Permission.SESSION_READ
    return Permission.SESSION_WRITE


def _security_error(status_code: int, code: str) -> JSONResponse:
    response = JSONResponse(
        status_code=status_code,
        content={"code": code, "detail": "request denied"},
    )
    if status_code == 401:
        response.headers["WWW-Authenticate"] = "Bearer"
    return response


def _observe_quality(app: FastAPI, pose: PoseFrame, abstained: bool) -> None:
    confidences = [
        min(item.visibility, item.presence) for item in pose.landmarks.values()
    ]
    coverage = sum(value >= 0.6 for value in confidences) / len(confidences)
    cast(DataQualityMonitor, app.state.data_quality).observe(
        DataQualitySample(
            landmark_coverage=coverage,
            mean_confidence=sum(confidences) / len(confidences),
            abstained=abstained,
            camera_valid=not abstained,
            tracking_failure=coverage < 0.5,
        )
    )
    drift_monitor = cast(DriftMonitor | None, app.state.drift_monitor)
    if drift_monitor is not None:
        drift_monitor.observe(
            {
                "landmark_coverage": coverage,
                "mean_confidence": sum(confidences) / len(confidences),
            }
        )
    counters = cast(ProductionCounters, app.state.production_counters)
    counters.increment("frames_total")
    if abstained:
        counters.increment("abstentions_total")


def _build_drift_monitor(reference: dict[str, object] | None) -> DriftMonitor | None:
    if reference is None:
        return None
    try:
        means = _float_mapping(reference["means"])
        deviations = _float_mapping(reference["standard_deviations"])
        minimum_samples = int(_number(reference.get("minimum_samples", 100)))
        threshold = _number(reference.get("standardized_shift_threshold", 1))
    except (KeyError, TypeError, ValueError) as error:
        raise ValueError("invalid drift reference configuration") from error
    return DriftMonitor(
        DriftReference(
            means=means,
            standard_deviations=deviations,
            minimum_samples=minimum_samples,
        ),
        standardized_shift_threshold=threshold,
    )


def _float_mapping(value: object) -> dict[str, float]:
    if not isinstance(value, Mapping):
        raise TypeError("feature reference must be a mapping")
    return {str(key): _number(item) for key, item in value.items()}


def _number(value: object) -> float:
    if not isinstance(value, (str, int, float)):
        raise TypeError("configuration value must be numeric")
    return float(value)
