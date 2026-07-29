"""Versioned HTTP request and response schemas plus domain mapping."""

from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

from fitness_coach.domain import (
    AnalysisResult,
    CoordinateSpace,
    ExerciseDefinition,
    FeedbackEvent,
    FeedbackSeverity,
    Landmark,
    LandmarkName,
    MetricValue,
    PoseFrame,
    RepEvent,
    SessionMetrics,
    SessionRecord,
    SetSummary,
)


class ApiModel(BaseModel):
    """Strict base model shared by the public version-one API."""

    model_config = ConfigDict(
        extra="forbid", str_strip_whitespace=True, allow_inf_nan=False
    )


class HealthResponse(ApiModel):
    status: Literal["ok"] = "ok"
    service: str
    version: str


class ReadinessResponse(HealthResponse):
    exercises_registered: int


class MetricsResponse(ApiModel):
    requests_total: int
    requests_in_flight: int
    average_duration_ms: float
    maximum_duration_ms: float
    responses_by_status: dict[str, int]


class ErrorResponse(ApiModel):
    code: str
    detail: str


class ExerciseResponse(ApiModel):
    exercise_id: str
    display_name: str
    version: int
    required_landmarks: tuple[LandmarkName, ...]
    phases: tuple[str, ...]


class StartSessionRequest(ApiModel):
    session_id: str = Field(min_length=1)
    started_at_ms: int = Field(ge=0)


class FinishSessionRequest(ApiModel):
    ended_at_ms: int = Field(ge=0)


class LandmarkRequest(ApiModel):
    name: LandmarkName
    x: float
    y: float
    z: float = 0.0
    visibility: float = Field(default=1.0, ge=0, le=1)
    presence: float = Field(default=1.0, ge=0, le=1)

    def to_domain(self) -> Landmark:
        return Landmark(
            name=self.name,
            x=self.x,
            y=self.y,
            z=self.z,
            visibility=self.visibility,
            presence=self.presence,
        )


class PoseFrameRequest(ApiModel):
    timestamp_ms: int = Field(ge=0)
    landmarks: tuple[LandmarkRequest, ...] = Field(min_length=1)
    coordinate_space: CoordinateSpace = CoordinateSpace.NORMALIZED_IMAGE
    track_id: str = Field(default="primary", min_length=1)

    @model_validator(mode="after")
    def validate_unique_landmarks(self) -> "PoseFrameRequest":
        names = tuple(item.name for item in self.landmarks)
        if len(names) != len(set(names)):
            raise ValueError("landmark names must be unique")
        return self

    def to_domain(self) -> PoseFrame:
        landmarks = {item.name: item.to_domain() for item in self.landmarks}
        return PoseFrame(
            timestamp_ms=self.timestamp_ms,
            landmarks=landmarks,
            coordinate_space=self.coordinate_space,
            track_id=self.track_id,
        )


class PhaseResponse(ApiModel):
    exercise_id: str
    phase_id: str
    entered_at_ms: int
    sequence_index: int


class MetricResponse(ApiModel):
    name: str
    value: float
    unit: str
    timestamp_ms: int | None
    side: str | None
    tags: dict[str, str]


class RepEventResponse(ApiModel):
    event_type: Literal["repetition"] = "repetition"
    exercise_id: str
    repetition_index: int
    timestamp_ms: int
    duration_ms: int
    score: float | None


class FeedbackEventResponse(ApiModel):
    event_type: Literal["feedback"] = "feedback"
    exercise_id: str
    rule_id: str
    message: str
    severity: FeedbackSeverity
    timestamp_ms: int
    context: dict[str, float]


EventResponse = Annotated[
    RepEventResponse | FeedbackEventResponse, Field(discriminator="event_type")
]


class AnalysisResponse(ApiModel):
    frame_timestamp_ms: int
    phase: PhaseResponse | None
    metrics: tuple[MetricResponse, ...]
    events: tuple[EventResponse, ...]


class SessionSummaryResponse(ApiModel):
    session_id: str
    exercise_id: str
    started_at_ms: int
    ended_at_ms: int | None
    duration_ms: int | None
    repetitions: int
    sets: int
    values: tuple[MetricResponse, ...]


class SetSummaryResponse(ApiModel):
    set_index: int
    started_at_ms: int
    ended_at_ms: int
    duration_ms: int
    repetitions: int
    values: tuple[MetricResponse, ...]


class SessionRecordResponse(ApiModel):
    summary: SessionSummaryResponse
    sets: tuple[SetSummaryResponse, ...]


def exercise_response(definition: ExerciseDefinition) -> ExerciseResponse:
    return ExerciseResponse(
        exercise_id=definition.exercise_id,
        display_name=definition.display_name,
        version=definition.version,
        required_landmarks=tuple(sorted(definition.required_landmarks)),
        phases=definition.phase_ids,
    )


def metric_response(metric: MetricValue) -> MetricResponse:
    return MetricResponse(
        name=metric.name,
        value=metric.value,
        unit=metric.unit.value,
        timestamp_ms=metric.timestamp_ms,
        side=None if metric.side is None else metric.side.value,
        tags=dict(metric.tags),
    )


def analysis_response(result: AnalysisResult) -> AnalysisResponse:
    phase = (
        None
        if result.phase is None
        else PhaseResponse(
            exercise_id=result.phase.exercise_id,
            phase_id=result.phase.phase_id,
            entered_at_ms=result.phase.entered_at_ms,
            sequence_index=result.phase.sequence_index,
        )
    )
    events: list[RepEventResponse | FeedbackEventResponse] = []
    for event in result.events:
        if isinstance(event, RepEvent):
            events.append(
                RepEventResponse(
                    exercise_id=event.exercise_id,
                    repetition_index=event.repetition_index,
                    timestamp_ms=event.timestamp_ms,
                    duration_ms=event.duration_ms,
                    score=event.score,
                )
            )
        elif isinstance(event, FeedbackEvent):
            events.append(
                FeedbackEventResponse(
                    exercise_id=event.exercise_id,
                    rule_id=event.rule_id,
                    message=event.message,
                    severity=event.severity,
                    timestamp_ms=event.timestamp_ms,
                    context=dict(event.context),
                )
            )
    return AnalysisResponse(
        frame_timestamp_ms=result.frame_timestamp_ms,
        phase=phase,
        metrics=tuple(metric_response(item) for item in result.metrics),
        events=tuple(events),
    )


def session_summary_response(summary: SessionMetrics) -> SessionSummaryResponse:
    return SessionSummaryResponse(
        session_id=summary.session_id,
        exercise_id=summary.exercise_id,
        started_at_ms=summary.started_at_ms,
        ended_at_ms=summary.ended_at_ms,
        duration_ms=summary.duration_ms,
        repetitions=summary.repetitions,
        sets=summary.sets,
        values=tuple(metric_response(item) for item in summary.values),
    )


def set_summary_response(summary: SetSummary) -> SetSummaryResponse:
    return SetSummaryResponse(
        set_index=summary.set_index,
        started_at_ms=summary.started_at_ms,
        ended_at_ms=summary.ended_at_ms,
        duration_ms=summary.duration_ms,
        repetitions=summary.repetitions,
        values=tuple(metric_response(item) for item in summary.values),
    )


def session_record_response(record: SessionRecord) -> SessionRecordResponse:
    return SessionRecordResponse(
        summary=session_summary_response(record.summary),
        sets=tuple(set_summary_response(item) for item in record.set_summaries),
    )
