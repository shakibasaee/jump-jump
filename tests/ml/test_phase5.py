"""Phase 5 feature, calibration, abstention, and comparison tests."""

import json
from datetime import UTC, datetime
from pathlib import Path

import numpy as np
import pytest
from pydantic import ValidationError

from fitness_coach.dataset.schema import (
    EXERCISE_FORM_ERRORS,
    EXERCISE_PHASES,
    SQUAT_FORM_ERROR_VIEWS,
    AnnotationState,
    CameraView,
    DatasetManifest,
    DatasetSplit,
    DataUseGrant,
    DeviceRecord,
    ExerciseProtocolRef,
    FormErrorAnnotation,
    FormErrorState,
    ParticipantRecord,
    PhaseAnnotation,
    RepBoundary,
    SessionRecord,
    SplitAssignment,
    SplitManifest,
    SquatLearningTask,
    TaskAnnotationStatus,
    TimeSpan,
    TrialAnnotation,
    TrialRecord,
    TrialValidity,
)
from fitness_coach.dataset.tools import canonical_sha256
from fitness_coach.domain import InferenceDevice, LandmarkName
from fitness_coach.evaluation.pose_schema import (
    BackendFamily,
    PoseTrace,
    TraceFrame,
    TraceLandmark,
    TracePose,
)
from fitness_coach.ml.baselines import temporal_summary
from fitness_coach.ml.calibration import (
    TemperatureScaler,
    expected_calibration_error,
    multiclass_brier_score,
    softmax,
)
from fitness_coach.ml.cli import main
from fitness_coach.ml.dataset import (
    FORM_ERROR_LABELS,
    PHASE_LABELS,
    TrialLearningInput,
    WindowDataset,
    build_window_dataset,
)
from fitness_coach.ml.evaluation import (
    boundary_metrics,
    compare_sources,
    selective_metrics,
)
from fitness_coach.ml.features import JOINTS, extract_sequence_features
from fitness_coach.ml.inference import (
    AbstentionPolicy,
    route_with_heuristic_fallback,
    select_prediction,
)
from fitness_coach.ml.schema import (
    FeatureDatasetManifest,
    LearningSource,
    LearningTask,
    PredictionProvenance,
    PredictionRecord,
)
from fitness_coach.ml.squat_target import (
    SQUAT_FORM_ERROR_DEFINITIONS,
    SQUAT_PHASE_LABELS,
    SQUAT_TASK_DEFINITIONS,
)


def _landmarks(
    offset: float = 0.0, confidence: float = 0.95
) -> dict[LandmarkName, TraceLandmark]:
    points = {
        LandmarkName.NOSE: (0.50, 0.18),
        LandmarkName.LEFT_SHOULDER: (0.42, 0.30),
        LandmarkName.RIGHT_SHOULDER: (0.58, 0.30),
        LandmarkName.LEFT_ELBOW: (0.36, 0.42),
        LandmarkName.RIGHT_ELBOW: (0.64, 0.42),
        LandmarkName.LEFT_WRIST: (0.32, 0.55),
        LandmarkName.RIGHT_WRIST: (0.68, 0.55),
        LandmarkName.LEFT_HIP: (0.45, 0.50),
        LandmarkName.RIGHT_HIP: (0.55, 0.50),
        LandmarkName.LEFT_KNEE: (0.44, 0.69),
        LandmarkName.RIGHT_KNEE: (0.56, 0.69),
        LandmarkName.LEFT_ANKLE: (0.43, 0.90),
        LandmarkName.RIGHT_ANKLE: (0.57, 0.90),
    }
    return {
        name: TraceLandmark(x=x, y=y + offset, confidence=confidence)
        for name, (x, y) in points.items()
    }


def _trace(*, missing: bool = False, low_confidence: bool = False) -> PoseTrace:
    frames = []
    for index, timestamp in enumerate((0, 100, 200, 300, 400)):
        poses = (
            ()
            if missing and index == 2
            else (
                TracePose(
                    track_id="primary",
                    landmarks=_landmarks(
                        offset=index * 0.01,
                        confidence=0.2 if low_confidence and index == 1 else 0.95,
                    ),
                ),
            )
        )
        frames.append(TraceFrame(timestamp_ms=timestamp, poses=poses))
    return PoseTrace(
        backend_id="mediapipe_lite",
        backend_family=BackendFamily.MEDIAPIPE,
        model_name="MediaPipe Pose",
        model_version="0.10.21",
        model_checksum="a" * 64,
        inference_device=InferenceDevice.CPU,
        landmark_schema="common-body-13-v1",
        image_width=640,
        image_height=480,
        mirrored=False,
        frames=tuple(frames),
    )


def _dataset_contracts() -> tuple[DatasetManifest, SplitManifest, TrialAnnotation]:
    participant = ParticipantRecord(
        participant_id="participant001",
        consented_at=datetime.now(UTC),
        consent_form_version="1.0.0",
        data_use_grants=(DataUseGrant.INTERNAL_ANALYSIS,),
    )
    device = DeviceRecord(
        device_id="device001",
        manufacturer="Example",
        model="Phone",
        operating_system="TestOS",
        browser_or_capture_app="Camera",
        camera_facing="front",
        width_px=640,
        height_px=480,
        nominal_fps=10,
        mirrored=False,
    )
    session = SessionRecord(
        session_id="session001",
        participant_id=participant.participant_id,
        device=device,
        recorded_at=datetime.now(UTC),
        location_type="lab",
        recorder_id="recorder001",
    )
    trial = TrialRecord(
        trial_id="trial001",
        session_id=session.session_id,
        protocol=ExerciseProtocolRef(exercise_id="squat", protocol_version="1.0.0"),
        camera_view=CameraView.SIDE_LEFT,
        video_path="videos/trial001.mp4",
        video_sha256="0" * 64,
        duration_ms=500,
    )
    dataset = DatasetManifest(
        dataset_name="phase5_test",
        dataset_version="1.0.0",
        created_at=datetime.now(UTC),
        protocol_document="docs/protocol.md",
        participants=(participant,),
        sessions=(session,),
        trials=(trial,),
    )
    splits = SplitManifest(
        dataset_name=dataset.dataset_name,
        dataset_version=dataset.dataset_version,
        source_manifest_sha256=canonical_sha256(
            dataset.model_dump(mode="json", exclude_none=True)
        ),
        seed="test",
        created_at=datetime.now(UTC),
        assignments=(
            SplitAssignment(
                participant_id=participant.participant_id,
                split=DatasetSplit.TRAIN,
            ),
        ),
    )
    annotation = TrialAnnotation(
        annotation_id="annotation001",
        trial_id=trial.trial_id,
        annotator_id="annotator001",
        annotation_tool="test",
        annotation_tool_version="1",
        created_at=datetime.now(UTC),
        annotator_confidence=0.95,
        trial_validity=TrialValidity.VALID,
        task_statuses=tuple(
            TaskAnnotationStatus(
                task=task,
                state=AnnotationState.ANNOTATED,
                confidence=0.95,
            )
            for task in SquatLearningTask
        ),
        reps=(
            RepBoundary(
                rep_index=1,
                span=TimeSpan(start_ms=100, end_ms=400),
                completed=True,
                confidence=0.95,
            ),
        ),
        phases=(
            PhaseAnnotation(
                phase_id="eccentric",
                span=TimeSpan(start_ms=100, end_ms=200),
                rep_index=1,
                confidence=0.9,
            ),
            PhaseAnnotation(
                phase_id="concentric",
                span=TimeSpan(start_ms=200, end_ms=400),
                rep_index=1,
                confidence=0.9,
            ),
        ),
        form_errors=(
            FormErrorAnnotation(
                label="insufficient_depth",
                state=FormErrorState.PRESENT,
                span=TimeSpan(start_ms=150, end_ms=250),
                rep_index=1,
                side="not_applicable",
                confidence=0.9,
                observable_evidence="hip remains above knee line",
            ),
            FormErrorAnnotation(
                label="excessive_torso_lean",
                state=FormErrorState.ABSENT,
                rep_index=1,
                side="not_applicable",
                confidence=0.9,
                observable_evidence="trunk stays within the protocol threshold",
            ),
            FormErrorAnnotation(
                label="left_right_knee_timing_difference",
                state=FormErrorState.UNOBSERVABLE,
                rep_index=1,
                side="bilateral",
                confidence=0.9,
                abstention_reason="unsupported_view",
            ),
        ),
        adjudicated=True,
    )
    return dataset, splits, annotation


def test_sequence_features_values_masks_and_derivatives() -> None:
    result = extract_sequence_features(_trace(missing=True))
    assert result.coordinates.shape == (5, len(JOINTS), 3)
    assert result.matrix().shape[1] == len(result.feature_names())
    assert np.allclose(result.coordinates[0, 7:9, :2].mean(axis=0), 0)
    assert result.angle_mask[0].all()
    assert not result.coordinate_mask[2].any()
    assert not result.velocity_mask[2].any()
    assert not result.velocity_mask[3].any()
    assert result.velocity_mask[1].all()
    with pytest.raises(ValueError, match="between 0 and 1"):
        extract_sequence_features(_trace(), confidence_threshold=2)

    low = extract_sequence_features(_trace(low_confidence=True))
    assert np.all(low.confidence[1] == pytest.approx(0.2))
    assert not low.coordinate_mask[1].any()


def test_squat_target_has_exact_tasks_and_observable_error_vocabulary() -> None:
    assert {item.task for item in SQUAT_TASK_DEFINITIONS} == {
        task.value for task in LearningTask
    }
    assert {item.label for item in SQUAT_FORM_ERROR_DEFINITIONS} == set(
        EXERCISE_FORM_ERRORS["squat"]
    )
    assert {
        item.label: frozenset(item.required_views)
        for item in SQUAT_FORM_ERROR_DEFINITIONS
    } == SQUAT_FORM_ERROR_VIEWS
    assert set(SQUAT_PHASE_LABELS) == set(EXERCISE_PHASES["squat"])
    assert "good_form" not in {item.label for item in SQUAT_FORM_ERROR_DEFINITIONS}
    assert all(item.uncertainty_option for item in SQUAT_TASK_DEFINITIONS)
    assert all(item.abstention_policy for item in SQUAT_TASK_DEFINITIONS)

    root = Path(__file__).parents[2]
    cvat = json.loads(
        (root / "dataset" / "cvat" / "labels-squat-v2.json").read_text(encoding="utf-8")
    )
    assert cvat["tasks"] == [item.task for item in SQUAT_TASK_DEFINITIONS]
    assert cvat["phase_values"] == list(SQUAT_PHASE_LABELS)
    assert cvat["form_error_definitions"] == {
        item.label: {
            "definition": item.definition,
            "supported_views": list(item.required_views),
            "uncertain": item.uncertainty_rule,
            "unobservable": item.abstention_rule,
        }
        for item in SQUAT_FORM_ERROR_DEFINITIONS
    }


def test_window_dataset_labels_subject_split_and_safe_round_trip(
    tmp_path: Path,
) -> None:
    dataset, splits, annotation = _dataset_contracts()
    result = build_window_dataset(
        dataset,
        splits,
        (TrialLearningInput("trial001", _trace(), annotation),),
        window_frames=4,
        stride_frames=2,
    )
    assert result.windows == 2
    assert result.features.shape[:2] == (2, 4)
    assert PHASE_LABELS[result.phase_labels[0, 1]] == "eccentric"
    assert result.phase_label_mask[0, 1]
    assert result.boundary_labels[0, 1, 0] == 1
    assert result.boundary_label_mask[0, 1]
    assert result.trial_validity_labels.tolist() == [1, 1]
    assert result.trial_validity_mask.tolist() == [True, True]
    assert result.form_error_labels[
        :, FORM_ERROR_LABELS.index("insufficient_depth")
    ].tolist() == [1, 1]
    assert result.form_error_mask[
        :, FORM_ERROR_LABELS.index("excessive_torso_lean")
    ].tolist() == [True, True]
    assert result.form_error_mask[
        :, FORM_ERROR_LABELS.index("left_right_knee_timing_difference")
    ].tolist() == [False, False]
    assert set(result.splits) == {"train"}

    output = tmp_path / "features.npz"
    result.save(output)
    loaded = WindowDataset.load(output)
    assert loaded.feature_names == result.feature_names
    assert np.array_equal(loaded.features, result.features)
    assert main(["inspect", str(output)]) == 0

    with pytest.raises(ValueError, match="not adjudicated"):
        build_window_dataset(
            dataset,
            splits,
            (
                TrialLearningInput(
                    "trial001",
                    _trace(),
                    annotation.model_copy(update={"adjudicated": False}),
                ),
            ),
            window_frames=4,
        )


def test_uncertain_trial_masks_all_targets_and_non_squat_is_rejected() -> None:
    dataset, splits, annotation = _dataset_contracts()
    uncertain_data = annotation.model_dump(mode="json")
    uncertain_data.update(
        {
            "trial_validity": "uncertain",
            "validity_reasons": ["occlusion"],
            "reps": [],
            "phases": [],
            "form_errors": [],
            "task_statuses": [
                {
                    "task": task.value,
                    "state": "uncertain"
                    if task is SquatLearningTask.TRIAL_VALIDITY
                    else "unobservable",
                    "confidence": 0.4,
                    "abstention_reason": "occlusion",
                }
                for task in SquatLearningTask
            ],
        }
    )
    uncertain = TrialAnnotation.model_validate(uncertain_data)
    result = build_window_dataset(
        dataset,
        splits,
        (TrialLearningInput("trial001", _trace(), uncertain),),
        window_frames=4,
    )
    assert result.trial_validity_labels.tolist() == [-1]
    assert not result.trial_validity_mask.any()
    assert not result.phase_label_mask.any()
    assert not result.boundary_label_mask.any()
    assert not result.form_error_mask.any()

    push_up_trial = dataset.trials[0].model_copy(
        update={
            "protocol": ExerciseProtocolRef(
                exercise_id="push_up", protocol_version="1.0.0"
            )
        }
    )
    push_up_dataset = dataset.model_copy(update={"trials": (push_up_trial,)})
    push_up_splits = splits.model_copy(
        update={
            "source_manifest_sha256": canonical_sha256(
                push_up_dataset.model_dump(mode="json", exclude_none=True)
            )
        }
    )
    with pytest.raises(ValueError, match="squat trials only"):
        build_window_dataset(
            push_up_dataset,
            push_up_splits,
            (TrialLearningInput("trial001", _trace(), annotation),),
            window_frames=4,
        )


@pytest.mark.parametrize(
    ("change", "message"),
    [
        ({"dataset_name": "other_dataset"}, "dataset name"),
        ({"dataset_version": "2.0.0"}, "dataset version"),
        ({"source_manifest_sha256": "0" * 64}, "source hash"),
    ],
)
def test_window_dataset_rejects_mismatched_split_identity(
    change: dict[str, object], message: str
) -> None:
    dataset, splits, annotation = _dataset_contracts()

    with pytest.raises(ValueError, match=message):
        build_window_dataset(
            dataset,
            splits.model_copy(update=change),
            (TrialLearningInput("trial001", _trace(), annotation),),
            window_frames=4,
        )


def test_temporal_summary_calibration_and_selective_fallback() -> None:
    features = np.asarray(
        [[[1.0], [2.0], [0.0]], [[3.0], [5.0], [7.0]]], dtype=np.float32
    )
    masks = np.asarray([[True, True, False], [True, True, True]])
    summary = temporal_summary(features, masks)
    assert summary.shape == (2, 5)
    assert summary[0].tolist() == pytest.approx([1.5, 0.5, 1, 2, 1])

    logits = np.asarray([[4.0, 0.1], [0.2, 3.5], [1.8, 1.0]], dtype=np.float64)
    labels = np.asarray([0, 1, 0], dtype=np.int64)
    scaler = TemperatureScaler.fit(logits, labels)
    probabilities = scaler.probabilities(logits)
    assert probabilities.sum(axis=1) == pytest.approx(1)
    assert expected_calibration_error(probabilities, labels, bins=3) >= 0
    assert multiclass_brier_score(probabilities, labels) >= 0
    assert softmax(logits).shape == logits.shape

    accepted = select_prediction(
        np.asarray([0.1, 0.9]),
        input_coverage=1,
        policy=AbstentionPolicy(),
        provenance=learned_provenance(),
    )
    routed = route_with_heuristic_fallback(
        accepted,
        ("squat", "push_up"),
        lambda: "jump",
        heuristic_provenance=heuristic_provenance(),
    )
    assert routed.value == "push_up" and routed.source == "learned"
    assert routed.provenance == learned_provenance()
    abstained = select_prediction(
        np.asarray([0.48, 0.52]),
        input_coverage=1,
        policy=AbstentionPolicy(),
        provenance=learned_provenance(),
    )
    fallback = route_with_heuristic_fallback(
        abstained,
        ("a", "b"),
        lambda: "heuristic",
        heuristic_provenance=heuristic_provenance(),
    )
    assert fallback.value == "heuristic" and fallback.source == "heuristic_fallback"
    assert fallback.provenance == heuristic_provenance()
    mandatory = route_with_heuristic_fallback(
        accepted,
        ("a", "b"),
        lambda: "heuristic",
        heuristic_provenance=heuristic_provenance(),
        mandatory_abstention_reason="bad_camera",
    )
    assert mandatory.value is None and mandatory.source == "abstained"


def learned_provenance() -> PredictionProvenance:
    return PredictionProvenance(
        model_id="causal_transformer",
        model_version="1.0.0",
        feature_schema_version=2,
        protocol_version="1.0.0",
        dataset_version="1.0.0",
    )


def heuristic_provenance() -> PredictionProvenance:
    return PredictionProvenance(
        model_id="push_up_heuristic",
        model_version="1",
        feature_schema_version=2,
        protocol_version="1.0.0",
        dataset_version="1.0.0",
    )


def _prediction(source: str, predicted: str | None = "valid") -> PredictionRecord:
    return PredictionRecord(
        trial_id="trial001",
        split=DatasetSplit.FROZEN_TEST,
        task=LearningTask.TRIAL_VALIDITY,
        true_label="valid",
        predicted_label=predicted,
        probabilities={"valid": 0.8, "invalid": 0.2},
        confidence=0.8,
        abstained=predicted is None,
        abstention_reason="low_confidence" if predicted is None else None,
        source=source,
        provenance=(
            learned_provenance() if source == "learned" else heuristic_provenance()
        ),
    )


def test_prediction_contract_comparison_and_schema_cli(tmp_path: Path) -> None:
    records = (_prediction("learned"), _prediction("heuristic"))
    assert selective_metrics((records[0],)).accuracy_on_accepted == 1
    assert compare_sources(records)["learned"]["coverage"] == 1
    boundaries = boundary_metrics((95, 310), (100, 300), tolerance_ms=20)
    assert boundaries.f1 == 1
    assert boundaries.timing_mae_ms == pytest.approx(7.5)
    with pytest.raises(ValueError, match="identical examples"):
        compare_sources(
            (
                records[0],
                _prediction("heuristic").model_copy(update={"trial_id": "trial002"}),
            )
        )
    with pytest.raises(ValidationError, match="sum to one"):
        _prediction("learned").model_copy(
            update={"probabilities": {"a": 0.5}}
        ).model_validate(
            _prediction("learned")
            .model_copy(update={"probabilities": {"a": 0.5}})
            .model_dump()
        )

    schemas = tmp_path / "schemas"
    assert main(["schema", "--output-directory", str(schemas)]) == 0
    tracked_schemas = Path(__file__).parents[2] / "benchmarks" / "phase5" / "schemas"
    for name in (
        "feature-dataset.schema.json",
        "prediction-record.schema.json",
        "model-artifact.schema.json",
    ):
        assert (schemas / name).read_bytes() == (tracked_schemas / name).read_bytes()
    specification = FeatureDatasetManifest(
        dataset_manifest_path="dataset.json",
        split_manifest_path="splits.json",
        pose_backend_id="mediapipe_lite",
        sources=(
            LearningSource(
                trial_id="trial001",
                trace_path="trace.json",
                annotation_path="annotation.json",
            ),
        ),
    )
    assert specification.window_frames == 64
