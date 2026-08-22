"""Phase 4 pose benchmark contract, metric, attribution, and CLI tests."""

import hashlib
import json
from datetime import UTC, datetime
from pathlib import Path

import pytest
from pydantic import ValidationError

from fitness_coach.dataset.schema import CameraView, FailureCase, TimeSpan
from fitness_coach.domain import InferenceDevice, LandmarkName
from fitness_coach.evaluation.pose_benchmark import (
    AttributionThresholds,
    evaluate_benchmark,
    evaluate_trace,
    load_benchmark,
    load_trace,
    render_markdown,
    write_report_json,
)
from fitness_coach.evaluation.pose_cli import main
from fitness_coach.evaluation.pose_schema import (
    COMMON_BODY_LANDMARKS,
    BackendFamily,
    BackendRun,
    BenchmarkVideo,
    EvidenceStatus,
    PipelineDiagnostics,
    PoseBenchmarkManifest,
    PoseTrace,
    TraceFrame,
    TraceLandmark,
    TracePose,
)


def landmarks(
    *, offset: float = 0.0, confidence: float = 1.0
) -> dict[LandmarkName, TraceLandmark]:
    points = {
        LandmarkName.NOSE: (0.50, 0.18),
        LandmarkName.LEFT_SHOULDER: (0.42, 0.30),
        LandmarkName.RIGHT_SHOULDER: (0.58, 0.30),
        LandmarkName.LEFT_ELBOW: (0.38, 0.43),
        LandmarkName.RIGHT_ELBOW: (0.62, 0.43),
        LandmarkName.LEFT_WRIST: (0.36, 0.56),
        LandmarkName.RIGHT_WRIST: (0.64, 0.56),
        LandmarkName.LEFT_HIP: (0.45, 0.50),
        LandmarkName.RIGHT_HIP: (0.55, 0.50),
        LandmarkName.LEFT_KNEE: (0.45, 0.68),
        LandmarkName.RIGHT_KNEE: (0.55, 0.68),
        LandmarkName.LEFT_ANKLE: (0.45, 0.88),
        LandmarkName.RIGHT_ANKLE: (0.55, 0.88),
    }
    return {
        name: TraceLandmark(
            x=x + offset,
            y=y + offset,
            confidence=confidence,
        )
        for name, (x, y) in points.items()
    }


def trace(
    backend_id: str = "mediapipe_lite",
    family: BackendFamily = BackendFamily.MEDIAPIPE,
    *,
    offset: float = 0.0,
    missing_frame: bool = False,
) -> PoseTrace:
    frames = []
    for index, timestamp in enumerate((0, 100, 200, 300)):
        poses = (
            ()
            if missing_frame and index == 1
            else (
                TracePose(
                    track_id="primary" if index != 3 else "track_alt",
                    landmarks=landmarks(offset=offset),
                ),
            )
        )
        frames.append(
            TraceFrame(
                timestamp_ms=timestamp,
                inference_ms=float(index + 1),
                process_rss_mb=100.0 + index,
                poses=poses,
            )
        )
    return PoseTrace(
        backend_id=backend_id,
        backend_family=family,
        model_name=backend_id,
        model_version="1.0",
        model_checksum="a" * 64,
        inference_device=InferenceDevice.CPU,
        landmark_schema="common-body-13-v1",
        image_width=640,
        image_height=480,
        mirrored=False,
        warmup_frames=1,
        frames=tuple(frames),
    )


def video(
    runs: tuple[BackendRun, ...],
    *,
    video_id: str = "video001",
    viewpoint: CameraView = CameraView.SIDE_LEFT,
    device_id: str = "device001",
    camera_valid: bool = True,
    confidence: float = 0.95,
) -> BenchmarkVideo:
    return BenchmarkVideo(
        video_id=video_id,
        participant_id="participant001",
        video_path=f"{video_id}.mp4",
        video_sha256="0" * 64,
        exercise_id="squat",
        viewpoint=viewpoint,
        device_id=device_id,
        device_model=device_id,
        width_px=640,
        height_px=480,
        mirrored=False,
        fps=10,
        duration_ms=400,
        stable_intervals=(TimeSpan(start_ms=0, end_ms=300),),
        camera_setup_valid=camera_valid,
        camera_failure_reasons=(
            () if camera_valid else (FailureCase.INCORRECT_CAMERA_ANGLE,)
        ),
        annotation_confidence=confidence,
        inter_rater_agreement=0.9,
        reference_trace_path="reference.json",
        runs=runs,
    )


def test_pose_trace_and_manifest_validation() -> None:
    result = trace()
    assert set(result.frames[0].poses[0].landmarks) == COMMON_BODY_LANDMARKS

    data = result.model_dump(mode="json")
    data["frames"][1]["timestamp_ms"] = 0
    with pytest.raises(ValidationError, match="strictly increasing"):
        PoseTrace.model_validate(data)

    data = result.model_dump(mode="json")
    data["warmup_frames"] = 4
    with pytest.raises(ValidationError, match="leave at least one"):
        PoseTrace.model_validate(data)

    run = BackendRun(backend_id="backend001", trace_path="trace.json")
    with pytest.raises(ValidationError, match="cannot traverse"):
        BackendRun(backend_id="backend001", trace_path="../trace.json")
    with pytest.raises(ValidationError, match="failure reasons"):
        video((run,), camera_valid=False).model_copy(
            update={"camera_failure_reasons": ()}
        ).model_validate(
            video((run,), camera_valid=False)
            .model_copy(update={"camera_failure_reasons": ()})
            .model_dump()
        )


def test_trace_metrics_cover_stability_reference_runtime_and_tracking() -> None:
    backend = trace(missing_frame=True, offset=0.01)
    reference = trace("human_reference", BackendFamily.HUMAN_REFERENCE)
    run = BackendRun(
        backend_id="mediapipe_lite",
        trace_path="mediapipe.json",
        pipeline_diagnostics=PipelineDiagnostics(
            rep_count_error=1,
            phase_f1=0.8,
            boundary_timing_mae_ms=150,
        ),
    )
    result = evaluate_trace(
        video((run,)),
        run,
        backend,
        reference=reference,
        confidence_threshold=0.5,
        reference_tolerance_ms=50,
        thresholds=AttributionThresholds(),
    )

    assert result.pose_absence_rate == pytest.approx(0.25)
    assert result.tracking_failure_rate == pytest.approx(0.25)
    assert result.track_fragments == 1
    assert result.track_id_switches == 1
    assert result.stationary_keypoint_jitter_nme == pytest.approx(0)
    assert result.stationary_joint_angle_sd_degrees == pytest.approx(0)
    assert result.reference_keypoint_nme is not None
    assert result.reference_joint_angle_mae_degrees == pytest.approx(0)
    assert result.inference_p50_ms == 3
    assert result.inference_p95_ms == 4
    assert result.peak_rss_mb == 103
    assert result.rss_growth_mb == 3
    assert result.attributed_error_sources == ("pose_estimation", "unresolved")


def test_error_attribution_separates_threshold_temporal_camera_and_labels() -> None:
    reference = trace("human_reference", BackendFamily.HUMAN_REFERENCE)
    base_trace = trace()
    temporal = BackendRun(
        backend_id="mediapipe_lite",
        trace_path="trace.json",
        pipeline_diagnostics=PipelineDiagnostics(rep_count_error=1),
    )
    threshold = temporal.model_copy(
        update={
            "pipeline_diagnostics": PipelineDiagnostics(
                rep_count_error=1, threshold_sweep_improved=True
            )
        }
    )
    temporal_result = evaluate_trace(
        video((temporal,)),
        temporal,
        base_trace,
        reference=reference,
        confidence_threshold=0.5,
        reference_tolerance_ms=50,
        thresholds=AttributionThresholds(),
    )
    threshold_result = evaluate_trace(
        video((threshold,)),
        threshold,
        base_trace,
        reference=reference,
        confidence_threshold=0.5,
        reference_tolerance_ms=50,
        thresholds=AttributionThresholds(),
    )
    ambiguous_video = video((temporal,), camera_valid=False, confidence=0.5).model_copy(
        update={"inter_rater_agreement": 0.2}
    )
    ambiguous_result = evaluate_trace(
        ambiguous_video,
        temporal,
        base_trace,
        reference=reference,
        confidence_threshold=0.5,
        reference_tolerance_ms=50,
        thresholds=AttributionThresholds(),
    )

    assert temporal_result.attributed_error_sources == ("temporal_logic",)
    assert threshold_result.attributed_error_sources == ("incorrect_thresholds",)
    assert ambiguous_result.attributed_error_sources == (
        "camera_setup",
        "ambiguous_labels",
        "unresolved",
    )


def write_benchmark_files(tmp_path: Path, *, real: bool = False) -> Path:
    reference = trace("human_reference", BackendFamily.HUMAN_REFERENCE)
    reference_path = tmp_path / "reference.json"
    reference_path.write_text(reference.model_dump_json(indent=2), encoding="utf-8")
    runs = []
    for backend_id, family in (
        ("mediapipe_lite", BackendFamily.MEDIAPIPE),
        ("rtmw_large", BackendFamily.RTMW),
        ("vitpose_huge", BackendFamily.OFFLINE_MODEL),
    ):
        path = tmp_path / f"{backend_id}.json"
        path.write_text(
            trace(backend_id, family).model_dump_json(indent=2), encoding="utf-8"
        )
        runs.append(
            BackendRun(
                backend_id=backend_id,
                trace_path=path.name,
                pipeline_diagnostics=PipelineDiagnostics(rep_count_error=0, phase_f1=1),
            )
        )
    videos = []
    for index, (viewpoint, device_id) in enumerate(
        ((CameraView.SIDE_LEFT, "device001"), (CameraView.FRONT_OBLIQUE, "device002")),
        start=1,
    ):
        video_path = tmp_path / f"video00{index}.mp4"
        video_path.write_bytes(b"synthetic video placeholder")
        checksum = hashlib.sha256(video_path.read_bytes()).hexdigest()
        item = video(
            tuple(runs),
            video_id=f"video00{index}",
            viewpoint=viewpoint,
            device_id=device_id,
        ).model_copy(
            update={
                "participant_id": f"participant00{index}",
                "video_sha256": checksum,
            }
        )
        videos.append(item)
    manifest = PoseBenchmarkManifest(
        benchmark_name="phase4_example",
        benchmark_version="1.0.0",
        created_at=datetime.now(UTC),
        evidence_status=EvidenceStatus.REAL if real else EvidenceStatus.SYNTHETIC,
        videos=tuple(videos),
    )
    path = tmp_path / "manifest.json"
    path.write_text(manifest.model_dump_json(indent=2), encoding="utf-8")
    return path


def test_end_to_end_report_publication_gates_and_strata(tmp_path: Path) -> None:
    draft_path = write_benchmark_files(tmp_path)
    draft = evaluate_benchmark(draft_path)
    assert not draft.publishable
    assert draft.publication_issues == ("evidence_status must be real",)
    assert len(draft.runs) == 6
    assert len(draft.strata) == 18
    assert "DRAFT — NOT PUBLISHABLE" in render_markdown(draft)

    data = json.loads(draft_path.read_text(encoding="utf-8"))
    data["evidence_status"] = "real"
    draft_path.write_text(json.dumps(data), encoding="utf-8")
    published = evaluate_benchmark(draft_path)
    assert published.publishable
    assert "Status: **PUBLISHABLE**" in render_markdown(published)

    output = tmp_path / "report.json"
    write_report_json(output, published)
    assert json.loads(output.read_text(encoding="utf-8"))["publishable"] is True
    assert load_benchmark(draft_path).evidence_status is EvidenceStatus.REAL
    assert load_trace(tmp_path / "mediapipe_lite.json").frames


def test_cli_evaluate_publish_and_schema(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    manifest = write_benchmark_files(tmp_path)
    json_output = tmp_path / "report.json"
    markdown_output = tmp_path / "report.md"
    schemas = tmp_path / "schemas"

    assert main(["evaluate", str(manifest)]) == 0
    assert '"publishable": false' in capsys.readouterr().out
    assert (
        main(
            [
                "evaluate",
                str(manifest),
                "--json-output",
                str(json_output),
                "--markdown-output",
                str(markdown_output),
            ]
        )
        == 0
    )
    assert json_output.is_file() and markdown_output.is_file()
    assert main(["evaluate", str(manifest), "--publish"]) == 2
    assert '"publishable": false' in capsys.readouterr().out
    assert main(["schema", "--output-directory", str(schemas)]) == 0
    tracked_schemas = Path(__file__).parents[2] / "benchmarks" / "phase4" / "schemas"
    for name in ("pose-benchmark-manifest.schema.json", "pose-trace.schema.json"):
        assert (schemas / name).read_bytes() == (tracked_schemas / name).read_bytes()
