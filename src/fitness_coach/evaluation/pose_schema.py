"""Versioned contracts for Phase 4 pose-pipeline benchmarks."""

from __future__ import annotations

from datetime import datetime
from enum import StrEnum
from pathlib import PurePosixPath
from typing import Literal, Self

from pydantic import BaseModel, ConfigDict, Field, model_validator

from fitness_coach.dataset.schema import CameraView, FailureCase, TimeSpan
from fitness_coach.domain import InferenceDevice, LandmarkName

IDENTIFIER_PATTERN = r"^[a-z][a-z0-9_-]{2,63}$"
SHA256_PATTERN = r"^[a-f0-9]{64}$"
SEMVER_PATTERN = r"^[0-9]+\.[0-9]+\.[0-9]+$"

COMMON_BODY_LANDMARKS = frozenset(
    {
        LandmarkName.NOSE,
        LandmarkName.LEFT_SHOULDER,
        LandmarkName.RIGHT_SHOULDER,
        LandmarkName.LEFT_ELBOW,
        LandmarkName.RIGHT_ELBOW,
        LandmarkName.LEFT_WRIST,
        LandmarkName.RIGHT_WRIST,
        LandmarkName.LEFT_HIP,
        LandmarkName.RIGHT_HIP,
        LandmarkName.LEFT_KNEE,
        LandmarkName.RIGHT_KNEE,
        LandmarkName.LEFT_ANKLE,
        LandmarkName.RIGHT_ANKLE,
    }
)


class BenchmarkModel(BaseModel):
    model_config = ConfigDict(
        extra="forbid", str_strip_whitespace=True, allow_inf_nan=False
    )


class EvidenceStatus(StrEnum):
    SYNTHETIC = "synthetic"
    REAL = "real"


class BackendFamily(StrEnum):
    MEDIAPIPE = "mediapipe"
    RTMPOSE = "rtmpose"
    RTMW = "rtmw"
    OFFLINE_MODEL = "offline_model"
    HUMAN_REFERENCE = "human_reference"
    OTHER = "other"


class ErrorSource(StrEnum):
    POSE_ESTIMATION = "pose_estimation"
    TEMPORAL_LOGIC = "temporal_logic"
    INCORRECT_THRESHOLDS = "incorrect_thresholds"
    CAMERA_SETUP = "camera_setup"
    AMBIGUOUS_LABELS = "ambiguous_labels"
    UNRESOLVED = "unresolved"


class TraceLandmark(BenchmarkModel):
    x: float
    y: float
    z: float = 0.0
    confidence: float = Field(ge=0, le=1)


class TracePose(BenchmarkModel):
    track_id: str = Field(pattern=IDENTIFIER_PATTERN)
    landmarks: dict[LandmarkName, TraceLandmark]


class TraceFrame(BenchmarkModel):
    timestamp_ms: int = Field(ge=0)
    inference_ms: float | None = Field(default=None, ge=0)
    process_rss_mb: float | None = Field(default=None, ge=0)
    poses: tuple[TracePose, ...] = ()


class PoseTrace(BenchmarkModel):
    schema_version: Literal[1] = 1
    backend_id: str = Field(pattern=IDENTIFIER_PATTERN)
    backend_family: BackendFamily
    model_name: str = Field(min_length=1)
    model_version: str = Field(min_length=1)
    model_checksum: str | None = Field(default=None, pattern=SHA256_PATTERN)
    inference_device: InferenceDevice
    landmark_schema: str = Field(min_length=1)
    coordinate_system: Literal["normalized_image"] = "normalized_image"
    image_width: int = Field(gt=0)
    image_height: int = Field(gt=0)
    mirrored: bool
    warmup_frames: int = Field(default=0, ge=0)
    frames: tuple[TraceFrame, ...] = Field(min_length=1)

    @model_validator(mode="after")
    def validate_frames(self) -> Self:
        timestamps = [frame.timestamp_ms for frame in self.frames]
        if timestamps != sorted(timestamps) or len(timestamps) != len(set(timestamps)):
            raise ValueError("trace frame timestamps must be strictly increasing")
        if self.warmup_frames >= len(self.frames):
            raise ValueError("warmup_frames must leave at least one measured frame")
        return self


class PipelineDiagnostics(BenchmarkModel):
    rep_count_error: int = Field(ge=0)
    phase_f1: float | None = Field(default=None, ge=0, le=1)
    boundary_timing_mae_ms: float | None = Field(default=None, ge=0)
    threshold_sweep_improved: bool = False

    @property
    def has_temporal_error(self) -> bool:
        return (
            self.rep_count_error > 0
            or (self.phase_f1 is not None and self.phase_f1 < 0.9)
            or (
                self.boundary_timing_mae_ms is not None
                and self.boundary_timing_mae_ms > 100
            )
        )


class BackendRun(BenchmarkModel):
    backend_id: str = Field(pattern=IDENTIFIER_PATTERN)
    trace_path: str
    pipeline_diagnostics: PipelineDiagnostics | None = None

    @model_validator(mode="after")
    def validate_path(self) -> Self:
        _validate_relative_path(self.trace_path)
        return self


class BenchmarkVideo(BenchmarkModel):
    video_id: str = Field(pattern=IDENTIFIER_PATTERN)
    participant_id: str = Field(pattern=IDENTIFIER_PATTERN)
    video_path: str
    video_sha256: str = Field(pattern=SHA256_PATTERN)
    exercise_id: Literal["squat", "push_up", "vertical_jump"]
    viewpoint: CameraView
    device_id: str = Field(pattern=IDENTIFIER_PATTERN)
    device_model: str = Field(min_length=1)
    width_px: int = Field(gt=0)
    height_px: int = Field(gt=0)
    mirrored: bool
    fps: float = Field(gt=0)
    duration_ms: int = Field(gt=0)
    stable_intervals: tuple[TimeSpan, ...] = ()
    failure_categories: tuple[FailureCase, ...] = ()
    camera_setup_valid: bool
    camera_failure_reasons: tuple[FailureCase, ...] = ()
    annotation_confidence: float = Field(ge=0, le=1)
    inter_rater_agreement: float | None = Field(default=None, ge=-1, le=1)
    reference_trace_path: str | None = None
    runs: tuple[BackendRun, ...] = Field(min_length=1)

    @model_validator(mode="after")
    def validate_video(self) -> Self:
        _validate_relative_path(self.video_path)
        if self.reference_trace_path is not None:
            _validate_relative_path(self.reference_trace_path)
        if self.camera_setup_valid and self.camera_failure_reasons:
            raise ValueError("valid camera setup cannot have failure reasons")
        if not self.camera_setup_valid and not self.camera_failure_reasons:
            raise ValueError("invalid camera setup needs failure reasons")
        if any(span.end_ms > self.duration_ms for span in self.stable_intervals):
            raise ValueError("stable interval exceeds video duration")
        backend_ids = [run.backend_id for run in self.runs]
        if len(backend_ids) != len(set(backend_ids)):
            raise ValueError("backend IDs must be unique within a video")
        return self


class PoseBenchmarkManifest(BenchmarkModel):
    schema_version: Literal[1] = 1
    benchmark_name: str = Field(pattern=IDENTIFIER_PATTERN)
    benchmark_version: str = Field(pattern=SEMVER_PATTERN)
    created_at: datetime
    evidence_status: EvidenceStatus
    required_landmarks: tuple[LandmarkName, ...] = tuple(
        sorted(COMMON_BODY_LANDMARKS, key=lambda item: item.value)
    )
    confidence_threshold: float = Field(default=0.5, ge=0, le=1)
    reference_match_tolerance_ms: int = Field(default=50, ge=0)
    videos: tuple[BenchmarkVideo, ...] = Field(min_length=1)

    @model_validator(mode="after")
    def validate_manifest(self) -> Self:
        video_ids = [video.video_id for video in self.videos]
        if len(video_ids) != len(set(video_ids)):
            raise ValueError("benchmark video IDs must be unique")
        if len(self.required_landmarks) != len(set(self.required_landmarks)):
            raise ValueError("required landmarks must be unique")
        return self


def _validate_relative_path(value: str) -> None:
    path = PurePosixPath(value)
    if path.is_absolute() or ".." in path.parts:
        raise ValueError("benchmark paths must be relative and cannot traverse")
