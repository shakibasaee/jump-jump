"""Versioned contracts for consented exercise-video datasets."""

from __future__ import annotations

import re
from collections.abc import Iterable
from datetime import datetime
from enum import StrEnum
from itertools import pairwise
from pathlib import PurePosixPath
from typing import Literal, Self

from pydantic import BaseModel, ConfigDict, Field, model_validator

IDENTIFIER_PATTERN = r"^[a-z][a-z0-9_-]{2,63}$"
SHA256_PATTERN = r"^[a-f0-9]{64}$"
SEMVER_PATTERN = r"^[0-9]+\.[0-9]+\.[0-9]+$"

EXERCISE_PHASES: dict[str, frozenset[str]] = {
    "squat": frozenset({"standing", "eccentric", "bottom", "concentric"}),
    "push_up": frozenset({"high_plank", "descent", "bottom", "ascent"}),
    "vertical_jump": frozenset(
        {"ready", "countermovement", "propulsion", "flight", "landing", "recovery"}
    ),
}
EXERCISE_FORM_ERRORS: dict[str, frozenset[str]] = {
    "squat": frozenset(
        {
            "insufficient_depth",
            "excessive_torso_lean",
            "left_right_knee_timing_difference",
        }
    ),
    "push_up": frozenset(
        {
            "limited_descent",
            "incomplete_elbow_extension",
            "hip_sag",
            "hip_pike",
            "head_independent",
            "support_shift",
        }
    ),
    "vertical_jump": frozenset(
        {
            "no_countermovement",
            "single_foot_takeoff",
            "asymmetric_takeoff",
            "asymmetric_landing",
            "pre_takeoff_step",
            "incomplete_recovery",
            "hip_reference_occluded",
        }
    ),
}
SQUAT_FORM_ERROR_VIEWS: dict[str, frozenset[str]] = {
    "insufficient_depth": frozenset(
        {"side_left", "side_right", "front_oblique", "rear_oblique"}
    ),
    "excessive_torso_lean": frozenset(
        {"side_left", "side_right", "front_oblique", "rear_oblique"}
    ),
    "left_right_knee_timing_difference": frozenset(
        {"front", "rear", "front_oblique", "rear_oblique"}
    ),
}


class DatasetModel(BaseModel):
    """Strict base for persisted dataset records."""

    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)


class CameraView(StrEnum):
    FRONT = "front"
    FRONT_OBLIQUE = "front_oblique"
    SIDE_LEFT = "side_left"
    SIDE_RIGHT = "side_right"
    REAR = "rear"
    REAR_OBLIQUE = "rear_oblique"
    UNKNOWN = "unknown"


class TrialValidity(StrEnum):
    VALID = "valid"
    INVALID = "invalid"
    UNCERTAIN = "uncertain"


class SquatLearningTask(StrEnum):
    TRIAL_VALIDITY = "trial_validity"
    PHASE_CLASSIFICATION = "phase_classification"
    REP_BOUNDARY_DETECTION = "rep_boundary_detection"
    FORM_ERROR = "form_error"


class AnnotationState(StrEnum):
    ANNOTATED = "annotated"
    UNCERTAIN = "uncertain"
    UNOBSERVABLE = "unobservable"


class FormErrorState(StrEnum):
    PRESENT = "present"
    ABSENT = "absent"
    UNCERTAIN = "uncertain"
    UNOBSERVABLE = "unobservable"


class TaskAbstentionReason(StrEnum):
    AMBIGUOUS_BOUNDARY = "ambiguous_boundary"
    AMBIGUOUS_PHASE = "ambiguous_phase"
    ANNOTATOR_DISAGREEMENT = "annotator_disagreement"
    INSUFFICIENT_EVIDENCE = "insufficient_evidence"
    LANDMARK_IDENTITY_UNCERTAIN = "landmark_identity_uncertain"
    OCCLUSION = "occlusion"
    OUTSIDE_PROTOCOL = "outside_protocol"
    UNSUPPORTED_VIEW = "unsupported_view"


class FailureCase(StrEnum):
    OCCLUSION = "occlusion"
    CROPPING = "cropping"
    BAD_LIGHTING = "bad_lighting"
    INCORRECT_CAMERA_ANGLE = "incorrect_camera_angle"
    MULTIPLE_PEOPLE = "multiple_people"
    FAST_MOVEMENT = "fast_movement"
    LOOSE_CLOTHING = "loose_clothing"
    LANDMARK_SWAPS = "landmark_swaps"
    NON_EXERCISE_MOVEMENT = "non_exercise_movement"


class ConsentStatus(StrEnum):
    CONSENTED = "consented"
    WITHDRAWN = "withdrawn"


class DataUseGrant(StrEnum):
    INTERNAL_ANALYSIS = "internal_analysis"
    DERIVED_PARTNER_SHARING = "derived_partner_sharing"
    RAW_PARTNER_SHARING = "raw_partner_sharing"
    PUBLIC_RAW_RELEASE = "public_raw_release"
    FUTURE_COMPATIBLE_RESEARCH = "future_compatible_research"


class TimeSpan(DatasetModel):
    start_ms: int = Field(ge=0)
    end_ms: int = Field(gt=0)

    @model_validator(mode="after")
    def validate_order(self) -> Self:
        if self.end_ms <= self.start_ms:
            raise ValueError("end_ms must be greater than start_ms")
        return self


class ParticipantRecord(DatasetModel):
    participant_id: str = Field(pattern=IDENTIFIER_PATTERN)
    consent_status: ConsentStatus = ConsentStatus.CONSENTED
    consented_at: datetime
    consent_form_version: str = Field(pattern=SEMVER_PATTERN)
    data_use_grants: tuple[DataUseGrant, ...]
    age_band: str | None = None
    self_described_gender: str | None = None
    skin_tone_scale: str | None = None
    mobility_notes_code: str | None = None

    @model_validator(mode="after")
    def validate_grants(self) -> Self:
        if len(self.data_use_grants) != len(set(self.data_use_grants)):
            raise ValueError("data-use grants must be unique")
        return self


class DeviceRecord(DatasetModel):
    device_id: str = Field(pattern=IDENTIFIER_PATTERN)
    manufacturer: str
    model: str
    operating_system: str
    browser_or_capture_app: str
    camera_facing: Literal["front", "rear", "external"]
    width_px: int = Field(ge=1)
    height_px: int = Field(ge=1)
    nominal_fps: float = Field(gt=0)
    mirrored: bool


class SessionRecord(DatasetModel):
    session_id: str = Field(pattern=IDENTIFIER_PATTERN)
    participant_id: str = Field(pattern=IDENTIFIER_PATTERN)
    device: DeviceRecord
    recorded_at: datetime
    location_type: Literal["home", "gym", "lab", "other"]
    recorder_id: str = Field(pattern=IDENTIFIER_PATTERN)


class ExerciseProtocolRef(DatasetModel):
    exercise_id: Literal["squat", "push_up", "vertical_jump"]
    protocol_version: str = Field(pattern=SEMVER_PATTERN)


class TrialRecord(DatasetModel):
    trial_id: str = Field(pattern=IDENTIFIER_PATTERN)
    session_id: str = Field(pattern=IDENTIFIER_PATTERN)
    protocol: ExerciseProtocolRef
    camera_view: CameraView
    video_path: str
    video_sha256: str = Field(pattern=SHA256_PATTERN)
    duration_ms: int = Field(gt=0)
    deliberate_failure_cases: tuple[FailureCase, ...] = ()
    annotation_paths: tuple[str, ...] = ()

    @model_validator(mode="after")
    def validate_paths(self) -> Self:
        for value in (self.video_path, *self.annotation_paths):
            path = PurePosixPath(value)
            if path.is_absolute() or ".." in path.parts:
                raise ValueError("dataset paths must be relative and cannot traverse")
        return self


class RepBoundary(DatasetModel):
    rep_index: int = Field(ge=1)
    span: TimeSpan
    completed: bool
    confidence: float = Field(ge=0, le=1)


class PhaseAnnotation(DatasetModel):
    phase_id: str = Field(pattern=IDENTIFIER_PATTERN)
    span: TimeSpan
    rep_index: int | None = Field(default=None, ge=1)
    confidence: float = Field(ge=0, le=1)


class TaskAnnotationStatus(DatasetModel):
    task: SquatLearningTask
    state: AnnotationState
    confidence: float = Field(ge=0, le=1)
    abstention_reason: TaskAbstentionReason | None = None
    detail: str | None = Field(default=None, min_length=1, max_length=500)

    @model_validator(mode="after")
    def validate_abstention(self) -> Self:
        if self.state is AnnotationState.ANNOTATED and self.abstention_reason:
            raise ValueError("annotated tasks cannot have an abstention reason")
        if self.state is not AnnotationState.ANNOTATED and not self.abstention_reason:
            raise ValueError(
                "uncertain or unobservable tasks need an abstention reason"
            )
        return self


class FormErrorAnnotation(DatasetModel):
    label: str = Field(pattern=IDENTIFIER_PATTERN)
    state: FormErrorState
    span: TimeSpan | None = None
    rep_index: int = Field(ge=1)
    side: Literal["left", "right", "bilateral", "center", "not_applicable"]
    confidence: float = Field(ge=0, le=1)
    observable_evidence: str | None = Field(default=None, min_length=1, max_length=500)
    abstention_reason: TaskAbstentionReason | None = None

    @model_validator(mode="after")
    def validate_state(self) -> Self:
        observable = self.state in (FormErrorState.PRESENT, FormErrorState.ABSENT)
        if observable and not self.observable_evidence:
            raise ValueError("present or absent form labels need observable evidence")
        if observable and self.abstention_reason:
            raise ValueError("present or absent form labels cannot abstain")
        if not observable and not self.abstention_reason:
            raise ValueError(
                "uncertain or unobservable form labels need an abstention reason"
            )
        if self.state is FormErrorState.PRESENT and self.span is None:
            raise ValueError("present form labels need an evidence span")
        if (
            self.state in (FormErrorState.ABSENT, FormErrorState.UNOBSERVABLE)
            and self.span
        ):
            raise ValueError("absent or unobservable form labels cannot have a span")
        expected_side = (
            "bilateral"
            if self.label == "left_right_knee_timing_difference"
            else "not_applicable"
        )
        if self.side != expected_side:
            raise ValueError(f"{self.label} form labels require side={expected_side}")
        return self


class OcclusionAnnotation(DatasetModel):
    span: TimeSpan
    body_regions: tuple[str, ...] = Field(min_length=1)
    cause: Literal[
        "self_occlusion",
        "object",
        "person",
        "cropping",
        "clothing",
        "unknown",
    ]
    severity: Literal["partial", "complete"]
    confidence: float = Field(ge=0, le=1)


class TrialAnnotation(DatasetModel):
    schema_version: Literal[2] = 2
    annotation_id: str = Field(pattern=IDENTIFIER_PATTERN)
    trial_id: str = Field(pattern=IDENTIFIER_PATTERN)
    exercise_id: Literal["squat"] = "squat"
    annotator_id: str = Field(pattern=IDENTIFIER_PATTERN)
    annotation_tool: str
    annotation_tool_version: str
    created_at: datetime
    annotator_confidence: float = Field(ge=0, le=1)
    trial_validity: TrialValidity
    validity_reasons: tuple[FailureCase, ...] = ()
    task_statuses: tuple[TaskAnnotationStatus, ...] = Field(min_length=4, max_length=4)
    reps: tuple[RepBoundary, ...] = ()
    phases: tuple[PhaseAnnotation, ...] = ()
    form_errors: tuple[FormErrorAnnotation, ...] = ()
    occlusions: tuple[OcclusionAnnotation, ...] = ()
    adjudicated: bool = False
    notes: str | None = Field(default=None, max_length=1000)

    @model_validator(mode="after")
    def validate_annotation(self) -> Self:
        statuses = {item.task: item for item in self.task_statuses}
        if len(statuses) != len(self.task_statuses) or set(statuses) != set(
            SquatLearningTask
        ):
            raise ValueError("task statuses must contain each squat learning task once")
        rep_indexes = [rep.rep_index for rep in self.reps]
        if len(rep_indexes) != len(set(rep_indexes)):
            raise ValueError("rep indexes must be unique")
        validity_status = statuses[SquatLearningTask.TRIAL_VALIDITY]
        if self.trial_validity is TrialValidity.VALID and self.validity_reasons:
            raise ValueError("valid trials cannot have validity reasons")
        if self.trial_validity is not TrialValidity.VALID and not self.validity_reasons:
            raise ValueError("invalid or uncertain trials need validity reasons")
        if self.trial_validity is TrialValidity.UNCERTAIN:
            if validity_status.state is AnnotationState.ANNOTATED:
                raise ValueError("uncertain validity cannot be marked annotated")
        elif validity_status.state is not AnnotationState.ANNOTATED:
            raise ValueError("valid or invalid trials need annotated validity")
        if self.trial_validity is not TrialValidity.VALID and (
            self.reps or self.phases or self.form_errors
        ):
            raise ValueError(
                "invalid or uncertain trials cannot contain movement labels"
            )
        movement_tasks = (
            SquatLearningTask.PHASE_CLASSIFICATION,
            SquatLearningTask.REP_BOUNDARY_DETECTION,
            SquatLearningTask.FORM_ERROR,
        )
        if self.trial_validity is not TrialValidity.VALID and any(
            statuses[task].state is AnnotationState.ANNOTATED for task in movement_tasks
        ):
            raise ValueError(
                "invalid or uncertain trials must abstain on movement tasks"
            )
        boundary_annotated = (
            statuses[SquatLearningTask.REP_BOUNDARY_DETECTION].state
            is AnnotationState.ANNOTATED
        )
        phase_annotated = (
            statuses[SquatLearningTask.PHASE_CLASSIFICATION].state
            is AnnotationState.ANNOTATED
        )
        form_annotated = (
            statuses[SquatLearningTask.FORM_ERROR].state is AnnotationState.ANNOTATED
        )
        if boundary_annotated != bool(self.reps):
            raise ValueError("annotated rep-boundary tasks need reps and vice versa")
        if phase_annotated != bool(self.phases):
            raise ValueError("annotated phase tasks need phase spans and vice versa")
        if form_annotated != bool(self.form_errors):
            raise ValueError(
                "annotated form-error tasks need assessments and vice versa"
            )
        if (phase_annotated or form_annotated) and not boundary_annotated:
            raise ValueError(
                "phase and form-error tasks require annotated rep boundaries"
            )
        known_reps = set(rep_indexes)
        rep_scoped: tuple[PhaseAnnotation | FormErrorAnnotation, ...] = (
            *self.phases,
            *self.form_errors,
        )
        referenced = {
            item.rep_index for item in rep_scoped if item.rep_index is not None
        }
        if not referenced <= known_reps:
            raise ValueError("phase or form error references an unknown rep")
        ordered_reps = sorted(self.reps, key=lambda item: item.span.start_ms)
        if any(
            first.span.end_ms > second.span.start_ms
            for first, second in pairwise(ordered_reps)
        ):
            raise ValueError("rep boundaries cannot overlap")
        reps_by_index = {item.rep_index: item.span for item in self.reps}
        for item in rep_scoped:
            if item.rep_index is None:
                continue
            rep_span = reps_by_index[item.rep_index]
            if item.span is not None and (
                item.span.start_ms < rep_span.start_ms
                or item.span.end_ms > rep_span.end_ms
            ):
                raise ValueError(
                    "rep-scoped labels must remain inside their rep boundary"
                )
        if form_annotated:
            expected = {
                (rep_index, label)
                for rep_index in rep_indexes
                for label in EXERCISE_FORM_ERRORS["squat"]
            }
            actual = {(item.rep_index, item.label) for item in self.form_errors}
            if len(actual) != len(self.form_errors) or actual != expected:
                raise ValueError(
                    "form-error assessments must cover every active label for every rep"
                )
        return self


class DatasetManifest(DatasetModel):
    schema_version: Literal[1] = 1
    dataset_name: str = Field(pattern=IDENTIFIER_PATTERN)
    dataset_version: str = Field(pattern=SEMVER_PATTERN)
    created_at: datetime
    protocol_document: str
    participants: tuple[ParticipantRecord, ...]
    sessions: tuple[SessionRecord, ...]
    trials: tuple[TrialRecord, ...]

    @model_validator(mode="after")
    def validate_references(self) -> Self:
        participant_ids = _unique(
            (item.participant_id for item in self.participants), "participant"
        )
        session_ids = _unique((item.session_id for item in self.sessions), "session")
        _unique((item.trial_id for item in self.trials), "trial")
        for session in self.sessions:
            if session.participant_id not in participant_ids:
                raise ValueError("session references an unknown participant")
        participants_by_id = {item.participant_id: item for item in self.participants}
        session_by_id = {item.session_id: item for item in self.sessions}
        for trial in self.trials:
            if trial.session_id not in session_ids:
                raise ValueError("trial references an unknown session")
            participant = session_by_id[trial.session_id].participant_id
            participant_record = participants_by_id[participant]
            if participant_record.consent_status is ConsentStatus.WITHDRAWN:
                raise ValueError("withdrawn participants cannot have trials")
            if DataUseGrant.INTERNAL_ANALYSIS not in participant_record.data_use_grants:
                raise ValueError("trials require an internal-analysis consent grant")
        return self


class DatasetSplit(StrEnum):
    TRAIN = "train"
    VALIDATION = "validation"
    FROZEN_TEST = "frozen_test"
    DIFFICULT_TEST = "difficult_test"


class SplitAssignment(DatasetModel):
    participant_id: str = Field(pattern=IDENTIFIER_PATTERN)
    split: DatasetSplit


class SplitManifest(DatasetModel):
    schema_version: Literal[1] = 1
    dataset_name: str
    dataset_version: str
    source_manifest_sha256: str = Field(pattern=SHA256_PATTERN)
    seed: str = Field(min_length=1)
    created_at: datetime
    assignments: tuple[SplitAssignment, ...]

    @model_validator(mode="after")
    def validate_unique_subjects(self) -> Self:
        _unique((item.participant_id for item in self.assignments), "split participant")
        return self


def _unique(values: Iterable[str], label: str) -> set[str]:
    items = list(values)
    if len(items) != len(set(items)):
        raise ValueError(f"{label} identifiers must be unique")
    return set(items)


def validate_identifier(value: str) -> bool:
    """Return whether a value conforms to the persisted identifier contract."""

    return re.fullmatch(IDENTIFIER_PATTERN, value) is not None
