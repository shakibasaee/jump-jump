"""Deterministic dataset validation, splitting, and agreement calculations."""

from __future__ import annotations

import hashlib
import itertools
import json
from collections import defaultdict
from collections.abc import Iterable, Sequence
from dataclasses import asdict, dataclass
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from fitness_coach.dataset.schema import (
    EXERCISE_FORM_ERRORS,
    EXERCISE_PHASES,
    SQUAT_FORM_ERROR_VIEWS,
    DatasetManifest,
    DatasetSplit,
    FormErrorState,
    SplitAssignment,
    SplitManifest,
    TrialAnnotation,
)


def canonical_sha256(value: Any) -> str:
    """Hash JSON-compatible data using stable key and whitespace rules."""

    payload = json.dumps(
        value, sort_keys=True, separators=(",", ":"), ensure_ascii=False
    ).encode()
    return hashlib.sha256(payload).hexdigest()


def load_manifest(path: Path) -> DatasetManifest:
    return DatasetManifest.model_validate_json(path.read_text(encoding="utf-8"))


def load_annotation(path: Path) -> TrialAnnotation:
    return TrialAnnotation.model_validate_json(path.read_text(encoding="utf-8"))


def validate_dataset(
    manifest_path: Path, *, require_files: bool = True
) -> tuple[DatasetManifest, tuple[str, ...]]:
    """Validate cross-file references, hashes, and annotation time bounds."""

    manifest = load_manifest(manifest_path)
    root = manifest_path.parent
    issues: list[str] = []
    for trial in manifest.trials:
        video = root / Path(trial.video_path)
        if require_files and not video.is_file():
            issues.append(f"missing video: {trial.video_path}")
        elif require_files and _file_sha256(video) != trial.video_sha256:
            issues.append(f"video checksum mismatch: {trial.video_path}")
        for relative in trial.annotation_paths:
            annotation_path = root / Path(relative)
            if not annotation_path.is_file():
                issues.append(f"missing annotation: {relative}")
                continue
            annotation = load_annotation(annotation_path)
            if annotation.trial_id != trial.trial_id:
                issues.append(f"annotation trial mismatch: {relative}")
            exercise_id = trial.protocol.exercise_id
            if annotation.exercise_id != exercise_id:
                issues.append(f"annotation exercise mismatch: {relative}")
            invalid_phases = sorted(
                {
                    item.phase_id
                    for item in annotation.phases
                    if item.phase_id not in EXERCISE_PHASES[exercise_id]
                }
            )
            invalid_errors = sorted(
                {
                    item.label
                    for item in annotation.form_errors
                    if item.label not in EXERCISE_FORM_ERRORS[exercise_id]
                }
            )
            if invalid_phases:
                issues.append(
                    f"invalid {exercise_id} phase labels in {relative}: "
                    + ", ".join(invalid_phases)
                )
            if invalid_errors:
                issues.append(
                    f"invalid {exercise_id} form labels in {relative}: "
                    + ", ".join(invalid_errors)
                )
            if exercise_id == "squat":
                unsupported = sorted(
                    {
                        item.label
                        for item in annotation.form_errors
                        if item.state is not FormErrorState.UNOBSERVABLE
                        and trial.camera_view.value
                        not in SQUAT_FORM_ERROR_VIEWS.get(item.label, frozenset())
                    }
                )
                if unsupported:
                    issues.append(
                        f"squat form labels not observable from "
                        f"{trial.camera_view.value} in {relative}: "
                        + ", ".join(unsupported)
                    )
            spans = [item.span for item in annotation.reps]
            spans.extend(item.span for item in annotation.phases)
            spans.extend(
                item.span for item in annotation.form_errors if item.span is not None
            )
            spans.extend(item.span for item in annotation.occlusions)
            if any(span.end_ms > trial.duration_ms for span in spans):
                issues.append(f"annotation exceeds trial duration: {relative}")
    return manifest, tuple(issues)


def generate_subject_disjoint_splits(
    manifest: DatasetManifest, *, seed: str = "phase3-v1"
) -> SplitManifest:
    """Create four deterministic participant-disjoint splits.

    Difficult-test subjects are selected only from participants with at least one
    deliberately recorded failure case. Remaining subjects are assigned by a
    stable keyed hash. At least four participants are required.
    """

    session_participant = {
        session.session_id: session.participant_id for session in manifest.sessions
    }
    participant_ids = sorted(
        {session_participant[trial.session_id] for trial in manifest.trials}
    )
    if len(participant_ids) < 4:
        raise ValueError(
            "at least four recorded participants are required for four splits"
        )
    difficult_candidates = {
        session_participant[trial.session_id]
        for trial in manifest.trials
        if trial.deliberate_failure_cases
    }
    difficult_count = max(1, round(len(participant_ids) * 0.1))
    if len(difficult_candidates) < difficult_count:
        raise ValueError("not enough participants with deliberate failure trials")
    difficult = _ordered(difficult_candidates, seed + ":difficult")[:difficult_count]
    remaining = [item for item in participant_ids if item not in difficult]
    ordered = _ordered(remaining, seed + ":standard")
    validation_count = max(1, round(len(participant_ids) * 0.15))
    frozen_count = max(1, round(len(participant_ids) * 0.15))
    if validation_count + frozen_count >= len(ordered):
        raise ValueError("not enough participants for a non-empty training split")
    frozen = ordered[:frozen_count]
    validation = ordered[frozen_count : frozen_count + validation_count]
    train = ordered[frozen_count + validation_count :]
    split_by_id = {
        **dict.fromkeys(train, DatasetSplit.TRAIN),
        **dict.fromkeys(validation, DatasetSplit.VALIDATION),
        **dict.fromkeys(frozen, DatasetSplit.FROZEN_TEST),
        **dict.fromkeys(difficult, DatasetSplit.DIFFICULT_TEST),
    }
    assignments = tuple(
        SplitAssignment(participant_id=item, split=split_by_id[item])
        for item in sorted(participant_ids)
    )
    return SplitManifest(
        dataset_name=manifest.dataset_name,
        dataset_version=manifest.dataset_version,
        source_manifest_sha256=canonical_sha256(
            manifest.model_dump(mode="json", exclude_none=True)
        ),
        seed=seed,
        created_at=datetime.now(UTC),
        assignments=assignments,
    )


@dataclass(frozen=True, slots=True)
class LabelAgreement:
    label: str
    units: int
    observed_agreement: float
    expected_agreement: float
    cohens_kappa: float | None
    positive_prevalence: float


@dataclass(frozen=True, slots=True)
class AgreementReport:
    annotation_files: int
    comparable_trials: int
    labels: tuple[LabelAgreement, ...]

    def as_dict(self) -> dict[str, Any]:
        return asdict(self)


def form_label_agreement(
    annotations: Sequence[TrialAnnotation], *, labels: Iterable[str] | None = None
) -> AgreementReport:
    """Measure pairwise binary Cohen agreement for each observable form label."""

    by_trial: dict[str, list[TrialAnnotation]] = defaultdict(list)
    for annotation in annotations:
        by_trial[annotation.trial_id].append(annotation)
    selected_labels = set(labels or ())
    if not selected_labels:
        selected_labels = {
            error.label
            for annotation in annotations
            for error in annotation.form_errors
        }
    observations: dict[str, list[tuple[bool, bool]]] = defaultdict(list)
    comparable_trials = 0
    for trial_annotations in by_trial.values():
        if len(trial_annotations) < 2:
            continue
        comparable_trials += 1
        for first, second in itertools.combinations(trial_annotations, 2):
            rep_indexes = {rep.rep_index for rep in (*first.reps, *second.reps)} or {0}
            first_labels = _form_observations(first)
            second_labels = _form_observations(second)
            for rep_index in rep_indexes:
                for label in selected_labels:
                    first_value = first_labels.get((rep_index, label))
                    second_value = second_labels.get((rep_index, label))
                    if first_value is None or second_value is None:
                        continue
                    observations[label].append((first_value, second_value))
    reports: list[LabelAgreement] = []
    for label in sorted(selected_labels):
        pairs = observations[label]
        if not pairs:
            continue
        observed = sum(first == second for first, second in pairs) / len(pairs)
        first_positive = sum(first for first, _ in pairs) / len(pairs)
        second_positive = sum(second for _, second in pairs) / len(pairs)
        expected = first_positive * second_positive + (1 - first_positive) * (
            1 - second_positive
        )
        kappa = None if expected == 1 else (observed - expected) / (1 - expected)
        reports.append(
            LabelAgreement(
                label=label,
                units=len(pairs),
                observed_agreement=observed,
                expected_agreement=expected,
                cohens_kappa=kappa,
                positive_prevalence=(first_positive + second_positive) / 2,
            )
        )
    return AgreementReport(
        annotation_files=len(annotations),
        comparable_trials=comparable_trials,
        labels=tuple(reports),
    )


def _form_observations(annotation: TrialAnnotation) -> dict[tuple[int, str], bool]:
    result: dict[tuple[int, str], bool] = {}
    for error in annotation.form_errors:
        if error.state in (FormErrorState.PRESENT, FormErrorState.ABSENT):
            result[(error.rep_index, error.label)] = (
                error.state is FormErrorState.PRESENT
            )
    return result


def _ordered(values: Iterable[str], seed: str) -> list[str]:
    return sorted(
        values,
        key=lambda item: hashlib.sha256(f"{seed}:{item}".encode()).hexdigest(),
    )


def _file_sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()
