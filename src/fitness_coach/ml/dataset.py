"""Windowed, subject-disjoint datasets built from pose traces and annotations."""

from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path
from typing import cast

import numpy as np
import numpy.typing as npt

from fitness_coach.dataset.schema import (
    AnnotationState,
    DatasetManifest,
    DatasetSplit,
    FormErrorState,
    SplitManifest,
    SquatLearningTask,
    TrialAnnotation,
    TrialValidity,
)
from fitness_coach.dataset.tools import canonical_sha256
from fitness_coach.evaluation.pose_schema import PoseTrace
from fitness_coach.ml.features import JOINTS, extract_sequence_features
from fitness_coach.ml.squat_target import (
    SQUAT_FORM_ERROR_LABELS,
    SQUAT_PHASE_LABELS,
    TRIAL_VALIDITY_LABELS,
)

PHASE_LABELS = SQUAT_PHASE_LABELS
FORM_ERROR_LABELS = SQUAT_FORM_ERROR_LABELS

FloatArray = npt.NDArray[np.float32]
IntArray = npt.NDArray[np.int64]
BoolArray = npt.NDArray[np.bool_]


@dataclass(frozen=True, slots=True)
class TrialLearningInput:
    trial_id: str
    trace: PoseTrace
    annotation: TrialAnnotation


@dataclass(frozen=True, slots=True)
class WindowDataset:
    features: FloatArray
    frame_mask: BoolArray
    confidence_masks: FloatArray
    phase_labels: IntArray
    phase_label_mask: BoolArray
    boundary_labels: FloatArray
    boundary_label_mask: BoolArray
    trial_validity_labels: IntArray
    trial_validity_mask: BoolArray
    form_error_labels: FloatArray
    form_error_mask: BoolArray
    trial_ids: tuple[str, ...]
    participant_ids: tuple[str, ...]
    splits: tuple[str, ...]
    feature_names: tuple[str, ...]

    @property
    def windows(self) -> int:
        return int(self.features.shape[0])

    def save(self, path: Path) -> None:
        """Persist without object arrays so loading never requires pickle."""

        path.parent.mkdir(parents=True, exist_ok=True)
        metadata = json.dumps(
            {
                "schema_version": 2,
                "exercise_id": "squat",
                "trial_validity_labels": TRIAL_VALIDITY_LABELS,
                "phase_labels": PHASE_LABELS,
                "form_error_labels": FORM_ERROR_LABELS,
                "feature_names": self.feature_names,
            },
            sort_keys=True,
        )
        np.savez_compressed(
            path,
            features=self.features,
            frame_mask=self.frame_mask,
            confidence_masks=self.confidence_masks,
            phase_labels=self.phase_labels,
            phase_label_mask=self.phase_label_mask,
            boundary_labels=self.boundary_labels,
            boundary_label_mask=self.boundary_label_mask,
            trial_validity_labels=self.trial_validity_labels,
            trial_validity_mask=self.trial_validity_mask,
            form_error_labels=self.form_error_labels,
            form_error_mask=self.form_error_mask,
            trial_ids=np.asarray(self.trial_ids),
            participant_ids=np.asarray(self.participant_ids),
            splits=np.asarray(self.splits),
            metadata=np.asarray(metadata),
        )

    @classmethod
    def load(cls, path: Path) -> WindowDataset:
        with np.load(path, allow_pickle=False) as archive:
            metadata = json.loads(str(archive["metadata"].item()))
            if metadata.get("schema_version") != 2:
                raise ValueError("unsupported feature dataset schema version")
            return cls(
                features=archive["features"].astype(np.float32),
                frame_mask=archive["frame_mask"].astype(np.bool_),
                confidence_masks=archive["confidence_masks"].astype(np.float32),
                phase_labels=archive["phase_labels"].astype(np.int64),
                phase_label_mask=archive["phase_label_mask"].astype(np.bool_),
                boundary_labels=archive["boundary_labels"].astype(np.float32),
                boundary_label_mask=archive["boundary_label_mask"].astype(np.bool_),
                trial_validity_labels=archive["trial_validity_labels"].astype(np.int64),
                trial_validity_mask=archive["trial_validity_mask"].astype(np.bool_),
                form_error_labels=archive["form_error_labels"].astype(np.float32),
                form_error_mask=archive["form_error_mask"].astype(np.bool_),
                trial_ids=tuple(str(item) for item in archive["trial_ids"]),
                participant_ids=tuple(str(item) for item in archive["participant_ids"]),
                splits=tuple(str(item) for item in archive["splits"]),
                feature_names=tuple(metadata["feature_names"]),
            )


def build_window_dataset(
    dataset: DatasetManifest,
    splits: SplitManifest,
    inputs: tuple[TrialLearningInput, ...],
    *,
    window_frames: int = 64,
    stride_frames: int = 16,
    confidence_threshold: float = 0.5,
    require_adjudicated: bool = True,
) -> WindowDataset:
    """Join consented trials, annotations, traces, and immutable subject splits."""

    if window_frames < 4 or stride_frames < 1:
        raise ValueError("window_frames must be >= 4 and stride_frames must be >= 1")
    if splits.dataset_name != dataset.dataset_name:
        raise ValueError("split manifest dataset name does not match dataset manifest")
    if splits.dataset_version != dataset.dataset_version:
        raise ValueError(
            "split manifest dataset version does not match dataset manifest"
        )
    manifest_hash = canonical_sha256(dataset.model_dump(mode="json", exclude_none=True))
    if splits.source_manifest_sha256 != manifest_hash:
        raise ValueError("split manifest source hash does not match dataset manifest")
    trial_map = {trial.trial_id: trial for trial in dataset.trials}
    session_participant = {
        session.session_id: session.participant_id for session in dataset.sessions
    }
    split_map = {item.participant_id: item.split for item in splits.assignments}
    if set(split_map) != {item.participant_id for item in dataset.participants}:
        raise ValueError(
            "split manifest must assign every dataset participant exactly once"
        )

    rows: list[dict[str, object]] = []
    feature_names: tuple[str, ...] = ()
    seen: set[str] = set()
    for item in inputs:
        if item.trial_id in seen:
            raise ValueError(f"duplicate learning input: {item.trial_id}")
        seen.add(item.trial_id)
        trial = trial_map.get(item.trial_id)
        if trial is None or item.annotation.trial_id != item.trial_id:
            raise ValueError(f"unmatched trial or annotation: {item.trial_id}")
        if require_adjudicated and not item.annotation.adjudicated:
            raise ValueError(f"annotation is not adjudicated: {item.trial_id}")
        participant = session_participant[trial.session_id]
        exercise = trial.protocol.exercise_id
        if exercise != "squat" or item.annotation.exercise_id != "squat":
            raise ValueError(
                f"first ML target accepts squat trials only: {item.trial_id}"
            )
        sequence = extract_sequence_features(
            item.trace, confidence_threshold=confidence_threshold
        )
        feature_names = sequence.feature_names()
        matrix = sequence.matrix()
        labels = _frame_labels(sequence.timestamps_ms, item.annotation)
        for start in range(0, sequence.frames, stride_frames):
            rows.append(
                _window(
                    matrix,
                    sequence.confidence,
                    sequence.timestamps_ms,
                    labels,
                    start=start,
                    size=window_frames,
                    trial_id=item.trial_id,
                    participant_id=participant,
                    split=split_map[participant],
                    annotation=item.annotation,
                )
            )
            if start + window_frames >= sequence.frames:
                break
    if not rows:
        raise ValueError("at least one learning input is required")
    return WindowDataset(
        features=np.stack([cast(FloatArray, row["features"]) for row in rows]).astype(
            np.float32
        ),
        frame_mask=np.stack(
            [cast(BoolArray, row["frame_mask"]) for row in rows]
        ).astype(np.bool_),
        confidence_masks=np.stack(
            [cast(FloatArray, row["confidence"]) for row in rows]
        ).astype(np.float32),
        phase_labels=np.stack([cast(IntArray, row["phase"]) for row in rows]).astype(
            np.int64
        ),
        phase_label_mask=np.stack(
            [cast(BoolArray, row["phase_mask"]) for row in rows]
        ).astype(np.bool_),
        boundary_labels=np.stack(
            [cast(FloatArray, row["boundary"]) for row in rows]
        ).astype(np.float32),
        boundary_label_mask=np.stack(
            [cast(BoolArray, row["boundary_mask"]) for row in rows]
        ).astype(np.bool_),
        trial_validity_labels=np.asarray(
            [row["trial_validity"] for row in rows], dtype=np.int64
        ),
        trial_validity_mask=np.asarray(
            [row["trial_validity_mask"] for row in rows], dtype=np.bool_
        ),
        form_error_labels=np.stack(
            [cast(FloatArray, row["form"]) for row in rows]
        ).astype(np.float32),
        form_error_mask=np.stack(
            [cast(BoolArray, row["form_mask"]) for row in rows]
        ).astype(np.bool_),
        trial_ids=tuple(str(row["trial_id"]) for row in rows),
        participant_ids=tuple(str(row["participant_id"]) for row in rows),
        splits=tuple(str(row["split"]) for row in rows),
        feature_names=feature_names,
    )


def _frame_labels(
    timestamps: IntArray, annotation: TrialAnnotation
) -> tuple[IntArray, BoolArray, FloatArray, BoolArray]:
    phase = np.full(len(timestamps), -1, dtype=np.int64)
    phase_mask = np.zeros(len(timestamps), dtype=np.bool_)
    boundary = np.zeros((len(timestamps), 2), dtype=np.float32)
    boundary_mask = np.zeros(len(timestamps), dtype=np.bool_)
    if _task_is_annotated(annotation, SquatLearningTask.PHASE_CLASSIFICATION):
        for item in annotation.phases:
            label = PHASE_LABELS.index(item.phase_id)
            selected = (timestamps >= item.span.start_ms) & (
                timestamps < item.span.end_ms
            )
            phase[selected] = label
            phase_mask[selected] = True
    if _task_is_annotated(annotation, SquatLearningTask.REP_BOUNDARY_DETECTION):
        boundary_mask[:] = True
        for rep in annotation.reps:
            start = int(np.argmin(np.abs(timestamps - rep.span.start_ms)))
            end = int(np.argmin(np.abs(timestamps - rep.span.end_ms)))
            boundary[start, 0] = 1
            boundary[end, 1] = 1
    return phase, phase_mask, boundary, boundary_mask


def _window(
    matrix: FloatArray,
    confidence: FloatArray,
    timestamps: IntArray,
    labels: tuple[IntArray, BoolArray, FloatArray, BoolArray],
    *,
    start: int,
    size: int,
    trial_id: str,
    participant_id: str,
    split: DatasetSplit,
    annotation: TrialAnnotation,
) -> dict[str, object]:
    end = min(start + size, matrix.shape[0])
    count = end - start
    features = np.zeros((size, matrix.shape[1]), dtype=np.float32)
    confidences = np.zeros((size, len(JOINTS)), dtype=np.float32)
    frame_mask = np.zeros(size, dtype=np.bool_)
    phase = np.full(size, -1, dtype=np.int64)
    phase_mask = np.zeros(size, dtype=np.bool_)
    boundary = np.zeros((size, 2), dtype=np.float32)
    boundary_mask = np.zeros(size, dtype=np.bool_)
    features[:count], confidences[:count] = matrix[start:end], confidence[start:end]
    frame_mask[:count] = True
    phase[:count], phase_mask[:count] = labels[0][start:end], labels[1][start:end]
    boundary[:count], boundary_mask[:count] = labels[2][start:end], labels[3][start:end]
    form = np.zeros(len(FORM_ERROR_LABELS), dtype=np.float32)
    form_mask = np.zeros(len(FORM_ERROR_LABELS), dtype=np.bool_)
    window_start_ms = int(timestamps[start])
    window_end_ms = int(timestamps[end - 1])
    reps_by_index = {item.rep_index: item.span for item in annotation.reps}
    for label_index, label in enumerate(FORM_ERROR_LABELS):
        assessments = []
        for error in annotation.form_errors:
            if error.label != label:
                continue
            rep_span = reps_by_index[error.rep_index]
            if (
                rep_span.start_ms <= window_end_ms
                and rep_span.end_ms >= window_start_ms
            ):
                assessments.append(error)
        positive = any(
            error.state is FormErrorState.PRESENT
            and error.span is not None
            and error.span.start_ms <= window_end_ms
            and error.span.end_ms >= window_start_ms
            for error in assessments
        )
        uncertain = any(
            error.state in (FormErrorState.UNCERTAIN, FormErrorState.UNOBSERVABLE)
            for error in assessments
        )
        if positive:
            form[label_index] = 1
            form_mask[label_index] = True
        elif not uncertain and any(
            error.state is FormErrorState.ABSENT for error in assessments
        ):
            form_mask[label_index] = True
    validity_mask = _task_is_annotated(annotation, SquatLearningTask.TRIAL_VALIDITY)
    validity_label = {
        TrialValidity.INVALID: 0,
        TrialValidity.VALID: 1,
        TrialValidity.UNCERTAIN: -1,
    }[annotation.trial_validity]
    return {
        "features": features,
        "confidence": confidences,
        "frame_mask": frame_mask,
        "phase": phase,
        "phase_mask": phase_mask,
        "boundary": boundary,
        "boundary_mask": boundary_mask,
        "trial_validity": validity_label,
        "trial_validity_mask": validity_mask,
        "form": form,
        "form_mask": form_mask,
        "trial_id": trial_id,
        "participant_id": participant_id,
        "split": split.value,
    }


def _task_is_annotated(annotation: TrialAnnotation, task: SquatLearningTask) -> bool:
    return next(
        item for item in annotation.task_statuses if item.task is task
    ).state is (AnnotationState.ANNOTATED)
