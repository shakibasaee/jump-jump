"""Versioned contracts for Phase 5 feature datasets and predictions."""

from __future__ import annotations

from enum import StrEnum
from pathlib import PurePosixPath
from typing import Literal, Self

from pydantic import BaseModel, ConfigDict, Field, model_validator

from fitness_coach.dataset.schema import (
    IDENTIFIER_PATTERN,
    SEMVER_PATTERN,
    DatasetSplit,
)


class LearningModel(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)


class LearningTask(StrEnum):
    TRIAL_VALIDITY = "trial_validity"
    PHASE_CLASSIFICATION = "phase_classification"
    REP_BOUNDARY_DETECTION = "rep_boundary_detection"
    FORM_ERROR = "form_error"


class ModelFamily(StrEnum):
    TEMPORAL_CONVOLUTION = "temporal_convolution"
    GRU = "gru"
    LSTM = "lstm"
    GRADIENT_BOOSTED = "gradient_boosted"
    ST_GCN = "st_gcn"
    CTR_GCN = "ctr_gcn"
    POSE_C3D = "pose_c3d"
    MOTIONBERT = "motionbert"
    CAUSAL_TRANSFORMER = "causal_transformer"


class LearningSource(LearningModel):
    trial_id: str = Field(pattern=IDENTIFIER_PATTERN)
    trace_path: str
    annotation_path: str

    @model_validator(mode="after")
    def validate_paths(self) -> Self:
        for value in (self.trace_path, self.annotation_path):
            path = PurePosixPath(value)
            if path.is_absolute() or ".." in path.parts:
                raise ValueError(
                    "learning source paths must be relative and cannot traverse"
                )
        return self


class FeatureDatasetManifest(LearningModel):
    schema_version: Literal[2] = 2
    exercise_id: Literal["squat"] = "squat"
    dataset_manifest_path: str
    split_manifest_path: str
    pose_backend_id: str = Field(pattern=IDENTIFIER_PATTERN)
    confidence_threshold: float = Field(default=0.5, ge=0, le=1)
    window_frames: int = Field(default=64, ge=4)
    stride_frames: int = Field(default=16, ge=1)
    require_adjudicated: bool = True
    sources: tuple[LearningSource, ...] = Field(min_length=1)

    @model_validator(mode="after")
    def validate_manifest(self) -> Self:
        for value in (self.dataset_manifest_path, self.split_manifest_path):
            path = PurePosixPath(value)
            if path.is_absolute() or ".." in path.parts:
                raise ValueError("manifest paths must be relative and cannot traverse")
        trial_ids = [source.trial_id for source in self.sources]
        if len(trial_ids) != len(set(trial_ids)):
            raise ValueError("learning source trial IDs must be unique")
        return self


class ModelArtifactMetadata(LearningModel):
    """Auditable identity for a trained checkpoint and its data lineage."""

    schema_version: Literal[2] = 2
    exercise_id: Literal["squat"] = "squat"
    model_id: str = Field(pattern=IDENTIFIER_PATTERN)
    model_version: str
    family: ModelFamily
    tasks: tuple[LearningTask, ...] = Field(min_length=1)
    checkpoint_sha256: str = Field(pattern=r"^[a-f0-9]{64}$")
    source_manifest_sha256: str = Field(pattern=r"^[a-f0-9]{64}$")
    feature_schema_version: int = Field(default=2, ge=1)
    pose_backend_id: str = Field(pattern=IDENTIFIER_PATTERN)
    landmark_schema_version: str
    coordinate_system: Literal["hip_centered_torso_normalized"]
    mirroring_normalized: bool
    random_seed: int
    training_device: str
    dependency_versions: dict[str, str]
    calibration_temperature: dict[LearningTask, float] = Field(default_factory=dict)
    abstention_thresholds: dict[LearningTask, float] = Field(default_factory=dict)

    @model_validator(mode="after")
    def validate_tasks(self) -> Self:
        if len(self.tasks) != len(set(self.tasks)):
            raise ValueError("model artifact tasks must be unique")
        if any(value <= 0 for value in self.calibration_temperature.values()):
            raise ValueError("calibration temperatures must be positive")
        if any(value < 0 or value > 1 for value in self.abstention_thresholds.values()):
            raise ValueError("abstention thresholds must be between zero and one")
        return self


class PredictionProvenance(LearningModel):
    """Required model, feature, protocol, and dataset identity for one output."""

    model_id: str = Field(pattern=IDENTIFIER_PATTERN)
    model_version: str = Field(min_length=1)
    feature_schema_version: int = Field(ge=1)
    protocol_version: str = Field(pattern=SEMVER_PATTERN)
    dataset_version: str = Field(pattern=SEMVER_PATTERN)


class PredictionRecord(LearningModel):
    schema_version: Literal[2] = 2
    exercise_id: Literal["squat"] = "squat"
    trial_id: str = Field(pattern=IDENTIFIER_PATTERN)
    split: DatasetSplit
    task: LearningTask
    true_label: str
    predicted_label: str | None = None
    probabilities: dict[str, float]
    confidence: float = Field(ge=0, le=1)
    abstained: bool
    abstention_reason: str | None = None
    source: Literal["learned", "heuristic", "heuristic_fallback"]
    provenance: PredictionProvenance

    @model_validator(mode="after")
    def validate_prediction(self) -> Self:
        if any(value < 0 or value > 1 for value in self.probabilities.values()):
            raise ValueError("probabilities must be between zero and one")
        if self.probabilities and abs(sum(self.probabilities.values()) - 1) > 1e-5:
            raise ValueError("probabilities must sum to one")
        if self.abstained and self.predicted_label is not None:
            raise ValueError("abstained predictions cannot have a predicted label")
        if not self.abstained and self.predicted_label is None:
            raise ValueError("non-abstained predictions need a predicted label")
        if self.abstained != (self.abstention_reason is not None):
            raise ValueError("abstention reason must be present exactly when abstained")
        return self
