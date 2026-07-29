"""FastAPI routes that adapt HTTP requests to application use cases."""

from typing import Annotated, cast

from fastapi import Depends, FastAPI, Request, Response, status
from fastapi.responses import JSONResponse

from fitness_coach import __version__
from fitness_coach.api.schemas import (
    AnalysisResponse,
    ErrorResponse,
    ExerciseResponse,
    FinishSessionRequest,
    HealthResponse,
    PoseFrameRequest,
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
from fitness_coach.exercises import UnknownExerciseError
from fitness_coach.sessions import (
    DuplicateSessionError,
    SessionError,
    SessionNotFoundError,
)


def _service(request: Request) -> FitnessCoachService:
    return cast(FitnessCoachService, request.app.state.service)


ServiceDependency = Annotated[FitnessCoachService, Depends(_service)]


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
    ):
        app.add_exception_handler(conflict_type, _conflict_handler)

    @app.get("/health/live", response_model=HealthResponse, tags=["health"])
    def live() -> HealthResponse:
        return HealthResponse(
            service=resolved.settings.service_name, version=__version__
        )

    @app.get("/health/ready", response_model=HealthResponse, tags=["health"])
    def ready(service: ServiceDependency) -> HealthResponse:
        service.catalog()
        return HealthResponse(
            service=resolved.settings.service_name, version=__version__
        )

    @app.get(
        "/v1/exercises",
        response_model=tuple[ExerciseResponse, ...],
        tags=["exercises"],
    )
    def catalog(service: ServiceDependency) -> tuple[ExerciseResponse, ...]:
        return tuple(exercise_response(item) for item in service.catalog())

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
    ) -> SessionSummaryResponse:
        summary = service.start_session(
            exercise_id=exercise_id,
            session_id=body.session_id,
            started_at_ms=body.started_at_ms,
        )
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
        return analysis_response(service.analyze(session_id, body.to_domain()))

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

    @app.get(
        "/v1/history",
        response_model=tuple[SessionRecordResponse, ...],
        tags=["history"],
    )
    def history(
        service: ServiceDependency, exercise_id: str | None = None
    ) -> tuple[SessionRecordResponse, ...]:
        return tuple(
            session_record_response(item)
            for item in service.history(exercise_id=exercise_id)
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

    return app
