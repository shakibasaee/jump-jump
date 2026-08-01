"""Windowed, subject-disjoint datasets built from pose traces and annotations."""

from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path
from typing import cast

import numpy as np
import numpy.typing as npt

from fitness_coach.dataset.schema import (
    DatasetManifest,
    DatasetSplit,
    SplitManifest,
    TrialAnnotation,
    TrialValidity,
)
from fitness_coach.evaluation.pose_schema import PoseTrace
from fitness_coach.ml.features import JOINTS, extract_sequence_features
from fitness_coach.ml.schema import FORM_ERROR_LABELS

EXERCISE_LABELS = ("squat", "push_up", "vertical_jump")
PHASE_LABELS = (
    "background",
    "squat.standing",
    "squat.eccentric",
    "squat.bottom",
    "squat.concentric",
    "push_up.high_plank",
    "push_up.descent",
    "push_up.bottom",
    "push_up.ascent",
    "vertical_jump.ready",
    "vertical_jump.countermovement",
    "vertical_jump.propulsion",
    "vertical_jump.flight",
    "vertical_jump.landing",
    "vertical_jump.recovery",
)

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
    exercise_labels: IntArray
    phase_labels: IntArray
    boundary_labels: FloatArray
    invalid_labels: IntArray
    form_error_labels: FloatArray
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
                "schema_version": 1,
                "exercise_labels": EXERCISE_LABELS,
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
            exercise_labels=self.exercise_labels,
            phase_labels=self.phase_labels,
            boundary_labels=self.boundary_labels,
            invalid_labels=self.invalid_labels,
            form_error_labels=self.form_error_labels,
            trial_ids=np.asarray(self.trial_ids),
            participant_ids=np.asarray(self.participant_ids),
            splits=np.asarray(self.splits),
            metadata=np.asarray(metadata),
        )

    @classmethod
    def load(cls, path: Path) -> WindowDataset:
        with np.load(path, allow_pickle=False) as archive:
            metadata = json.loads(str(archive["metadata"].item()))
            if metadata.get("schema_version") != 1:
                raise ValueError("unsupported feature dataset schema version")
            return cls(
                features=archive["features"].astype(np.float32),
                frame_mask=archive["frame_mask"].astype(np.bool_),
                confidence_masks=archive["confidence_masks"].astype(np.float32),
                exercise_labels=archive["exercise_labels"].astype(np.int64),
                phase_labels=archive["phase_labels"].astype(np.int64),
                boundary_labels=archive["boundary_labels"].astype(np.float32),
                invalid_labels=archive["invalid_labels"].astype(np.int64),
                form_error_labels=archive["form_error_labels"].astype(np.float32),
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
        sequence = extract_sequence_features(
            item.trace, confidence_threshold=confidence_threshold
        )
        feature_names = sequence.feature_names()
        matrix = sequence.matrix()
        labels = _frame_labels(sequence.timestamps_ms, exercise, item.annotation)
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
                    exercise=exercise,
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
        exercise_labels=np.asarray([row["exercise"] for row in rows], dtype=np.int64),
        phase_labels=np.stack([cast(IntArray, row["phase"]) for row in rows]).astype(
            np.int64
        ),
        boundary_labels=np.stack(
            [cast(FloatArray, row["boundary"]) for row in rows]
        ).astype(np.float32),
        invalid_labels=np.asarray([row["invalid"] for row in rows], dtype=np.int64),
        form_error_labels=np.stack(
            [cast(FloatArray, row["form"]) for row in rows]
        ).astype(np.float32),
        trial_ids=tuple(str(row["trial_id"]) for row in rows),
        participant_ids=tuple(str(row["participant_id"]) for row in rows),
        splits=tuple(str(row["split"]) for row in rows),
        feature_names=feature_names,
    )


def _frame_labels(
    timestamps: IntArray, exercise: str, annotation: TrialAnnotation
) -> tuple[IntArray, FloatArray]:
    phase = np.zeros(len(timestamps), dtype=np.int64)
    boundary = np.zeros((len(timestamps), 2), dtype=np.float32)
    for item in annotation.phases:
        key = f"{exercise}.{item.phase_id}"
        label = PHASE_LABELS.index(key)
        phase[(timestamps >= item.span.start_ms) & (timestamps < item.span.end_ms)] = (
            label
        )
    for rep in annotation.reps:
        start = int(np.argmin(np.abs(timestamps - rep.span.start_ms)))
        end = int(np.argmin(np.abs(timestamps - rep.span.end_ms)))
        boundary[start, 0] = 1
        boundary[end, 1] = 1
    return phase, boundary


def _window(
    matrix: FloatArray,
    confidence: FloatArray,
    timestamps: IntArray,
    labels: tuple[IntArray, FloatArray],
    *,
    start: int,
    size: int,
    trial_id: str,
    participant_id: str,
    split: DatasetSplit,
    exercise: str,
    annotation: TrialAnnotation,
) -> dict[str, object]:
    end = min(start + size, matrix.shape[0])
    count = end - start
    features = np.zeros((size, matrix.shape[1]), dtype=np.float32)
    confidences = np.zeros((size, len(JOINTS)), dtype=np.float32)
    frame_mask = np.zeros(size, dtype=np.bool_)
    phase = np.full(size, -1, dtype=np.int64)
    boundary = np.zeros((size, 2), dtype=np.float32)
    features[:count], confidences[:count] = matrix[start:end], confidence[start:end]
    frame_mask[:count] = True
    phase[:count], boundary[:count] = labels[0][start:end], labels[1][start:end]
    form = np.zeros(len(FORM_ERROR_LABELS), dtype=np.float32)
    window_start_ms = int(timestamps[start])
    window_end_ms = int(timestamps[end - 1])
    for error in annotation.form_errors:
        overlaps = (
            error.span.start_ms <= window_end_ms
            and error.span.end_ms >= window_start_ms
        )
        if overlaps and error.label in FORM_ERROR_LABELS:
            form[FORM_ERROR_LABELS.index(error.label)] = 1
    return {
        "features": features,
        "confidence": confidences,
        "frame_mask": frame_mask,
        "exercise": EXERCISE_LABELS.index(exercise),
        "phase": phase,
        "boundary": boundary,
        "invalid": int(annotation.trial_validity is not TrialValidity.VALID),
        "form": form,
        "trial_id": trial_id,
        "participant_id": participant_id,
        "split": split.value,
    }
