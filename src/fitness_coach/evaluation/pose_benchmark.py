"""Backend-neutral Phase 4 pose-pipeline evaluation."""

from __future__ import annotations

import hashlib
import json
import math
import statistics
from collections import defaultdict
from collections.abc import Iterable
from dataclasses import asdict, dataclass
from datetime import UTC, datetime
from pathlib import Path

from fitness_coach.biomechanics import angle_degrees
from fitness_coach.domain import LandmarkName
from fitness_coach.evaluation.pose_schema import (
    COMMON_BODY_LANDMARKS,
    BackendFamily,
    BackendRun,
    BenchmarkVideo,
    ErrorSource,
    EvidenceStatus,
    PipelineDiagnostics,
    PoseBenchmarkManifest,
    PoseTrace,
    TraceFrame,
    TracePose,
)

ANGLE_SPECS: dict[str, tuple[LandmarkName, LandmarkName, LandmarkName]] = {
    "left_elbow": (
        LandmarkName.LEFT_SHOULDER,
        LandmarkName.LEFT_ELBOW,
        LandmarkName.LEFT_WRIST,
    ),
    "right_elbow": (
        LandmarkName.RIGHT_SHOULDER,
        LandmarkName.RIGHT_ELBOW,
        LandmarkName.RIGHT_WRIST,
    ),
    "left_hip": (
        LandmarkName.LEFT_SHOULDER,
        LandmarkName.LEFT_HIP,
        LandmarkName.LEFT_KNEE,
    ),
    "right_hip": (
        LandmarkName.RIGHT_SHOULDER,
        LandmarkName.RIGHT_HIP,
        LandmarkName.RIGHT_KNEE,
    ),
    "left_knee": (
        LandmarkName.LEFT_HIP,
        LandmarkName.LEFT_KNEE,
        LandmarkName.LEFT_ANKLE,
    ),
    "right_knee": (
        LandmarkName.RIGHT_HIP,
        LandmarkName.RIGHT_KNEE,
        LandmarkName.RIGHT_ANKLE,
    ),
}


@dataclass(frozen=True, slots=True)
class AttributionThresholds:
    tracking_failure_rate: float = 0.05
    keypoint_nme: float = 0.05
    stationary_jitter_nme: float = 0.03
    annotation_confidence: float = 0.75
    inter_rater_agreement: float = 0.60


DEFAULT_ATTRIBUTION_THRESHOLDS = AttributionThresholds()
DEFAULT_REQUIRED_LANDMARKS = tuple(
    sorted(COMMON_BODY_LANDMARKS, key=lambda item: item.value)
)


@dataclass(frozen=True, slots=True)
class RunMetrics:
    video_id: str
    backend_id: str
    backend_family: str
    model_name: str
    exercise_id: str
    failure_categories: tuple[str, ...]
    viewpoint: str
    device_id: str
    device_model: str
    frames: int
    pose_absence_rate: float
    tracking_failure_rate: float
    track_fragments: int
    track_id_switches: int
    stationary_keypoint_jitter_nme: float | None
    stationary_joint_angle_sd_degrees: float | None
    reference_keypoint_nme: float | None
    reference_joint_angle_mae_degrees: float | None
    inference_p50_ms: float | None
    inference_p95_ms: float | None
    throughput_fps: float | None
    peak_rss_mb: float | None
    rss_growth_mb: float | None
    attributed_error_sources: tuple[str, ...]


@dataclass(frozen=True, slots=True)
class StratumMetrics:
    backend_id: str
    dimension: str
    value: str
    videos: int
    pose_absence_rate: float
    tracking_failure_rate: float
    mean_track_fragments: float
    mean_track_id_switches: float
    stationary_keypoint_jitter_nme: float | None
    stationary_joint_angle_sd_degrees: float | None
    reference_keypoint_nme: float | None
    reference_joint_angle_mae_degrees: float | None
    inference_p50_ms: float | None
    inference_p95_ms: float | None
    throughput_fps: float | None
    peak_rss_mb: float | None
    rss_growth_mb: float | None


@dataclass(frozen=True, slots=True)
class BenchmarkReport:
    schema_version: int
    benchmark_name: str
    benchmark_version: str
    evidence_status: str
    generated_at: str
    validation_issues: tuple[str, ...]
    publication_issues: tuple[str, ...]
    runs: tuple[RunMetrics, ...]
    strata: tuple[StratumMetrics, ...]

    @property
    def publishable(self) -> bool:
        return not self.validation_issues and not self.publication_issues

    def as_dict(self) -> dict[str, object]:
        return {
            "schema_version": self.schema_version,
            "benchmark_name": self.benchmark_name,
            "benchmark_version": self.benchmark_version,
            "evidence_status": self.evidence_status,
            "generated_at": self.generated_at,
            "publishable": self.publishable,
            "validation_issues": list(self.validation_issues),
            "publication_issues": list(self.publication_issues),
            "runs": [asdict(item) for item in self.runs],
            "strata": [asdict(item) for item in self.strata],
        }


def load_benchmark(path: Path) -> PoseBenchmarkManifest:
    return PoseBenchmarkManifest.model_validate_json(path.read_text(encoding="utf-8"))


def load_trace(path: Path) -> PoseTrace:
    return PoseTrace.model_validate_json(path.read_text(encoding="utf-8"))


def evaluate_benchmark(
    manifest_path: Path,
    *,
    require_videos: bool = True,
    thresholds: AttributionThresholds = DEFAULT_ATTRIBUTION_THRESHOLDS,
) -> BenchmarkReport:
    """Evaluate canonical traces and return a publication-readiness report."""

    manifest = load_benchmark(manifest_path)
    root = manifest_path.parent
    validation_issues = list(_validate_files(manifest, root, require_videos))
    runs: list[RunMetrics] = []
    families_by_video: dict[str, set[BackendFamily]] = defaultdict(set)
    for video in manifest.videos:
        reference = (
            load_trace(root / video.reference_trace_path)
            if video.reference_trace_path is not None
            and (root / video.reference_trace_path).is_file()
            else None
        )
        if reference is not None:
            if reference.backend_family is not BackendFamily.HUMAN_REFERENCE:
                validation_issues.append(
                    f"reference trace is not human reference for {video.video_id}"
                )
            validation_issues.extend(
                _trace_metadata_issues(video, reference, reference=True)
            )
        for run in video.runs:
            trace_path = root / run.trace_path
            if not trace_path.is_file():
                continue
            trace = load_trace(trace_path)
            if trace.backend_id != run.backend_id:
                validation_issues.append(
                    f"trace backend mismatch for {video.video_id}/{run.backend_id}"
                )
                continue
            validation_issues.extend(_trace_metadata_issues(video, trace))
            families_by_video[video.video_id].add(trace.backend_family)
            runs.append(
                evaluate_trace(
                    video,
                    run,
                    trace,
                    reference=reference,
                    confidence_threshold=manifest.confidence_threshold,
                    reference_tolerance_ms=manifest.reference_match_tolerance_ms,
                    required_landmarks=manifest.required_landmarks,
                    thresholds=thresholds,
                )
            )
    publication_issues = _publication_issues(
        manifest,
        runs,
        families_by_video,
        tuple(validation_issues),
    )
    return BenchmarkReport(
        schema_version=1,
        benchmark_name=manifest.benchmark_name,
        benchmark_version=manifest.benchmark_version,
        evidence_status=manifest.evidence_status.value,
        generated_at=datetime.now(UTC).isoformat(),
        validation_issues=tuple(validation_issues),
        publication_issues=publication_issues,
        runs=tuple(runs),
        strata=_stratify(runs),
    )


def evaluate_trace(
    video: BenchmarkVideo,
    run: BackendRun,
    trace: PoseTrace,
    *,
    reference: PoseTrace | None,
    confidence_threshold: float,
    reference_tolerance_ms: int,
    thresholds: AttributionThresholds,
    required_landmarks: tuple[LandmarkName, ...] = DEFAULT_REQUIRED_LANDMARKS,
) -> RunMetrics:
    required = required_landmarks
    selected = [_select_pose(frame) for frame in trace.frames]
    pose_absence = sum(pose is None for pose in selected)
    failed = sum(
        pose is None
        or any(
            name not in pose.landmarks
            or pose.landmarks[name].confidence < confidence_threshold
            for name in required
        )
        for pose in selected
    )
    fragments, switches = _tracking_events(selected)
    jitter, angle_sd = _stationary_stability(
        trace,
        video,
        confidence_threshold=confidence_threshold,
        required=required,
    )
    reference_nme, reference_angle_mae = _reference_errors(
        trace,
        reference,
        confidence_threshold=confidence_threshold,
        tolerance_ms=reference_tolerance_ms,
        required=required,
    )
    measured_frames = trace.frames[trace.warmup_frames :]
    latencies = [
        frame.inference_ms
        for frame in measured_frames
        if frame.inference_ms is not None
    ]
    rss = [
        frame.process_rss_mb
        for frame in trace.frames
        if frame.process_rss_mb is not None
    ]
    tracking_failure_rate = failed / len(trace.frames)
    sources = _attribute_errors(
        video,
        run.pipeline_diagnostics,
        tracking_failure_rate=tracking_failure_rate,
        reference_nme=reference_nme,
        jitter=jitter,
        thresholds=thresholds,
    )
    return RunMetrics(
        video_id=video.video_id,
        backend_id=trace.backend_id,
        backend_family=trace.backend_family.value,
        model_name=trace.model_name,
        exercise_id=video.exercise_id,
        failure_categories=tuple(item.value for item in video.failure_categories),
        viewpoint=video.viewpoint.value,
        device_id=video.device_id,
        device_model=video.device_model,
        frames=len(trace.frames),
        pose_absence_rate=pose_absence / len(trace.frames),
        tracking_failure_rate=tracking_failure_rate,
        track_fragments=fragments,
        track_id_switches=switches,
        stationary_keypoint_jitter_nme=jitter,
        stationary_joint_angle_sd_degrees=angle_sd,
        reference_keypoint_nme=reference_nme,
        reference_joint_angle_mae_degrees=reference_angle_mae,
        inference_p50_ms=_percentile(latencies, 0.50),
        inference_p95_ms=_percentile(latencies, 0.95),
        throughput_fps=(
            None
            if not latencies or statistics.fmean(latencies) == 0
            else 1000 / statistics.fmean(latencies)
        ),
        peak_rss_mb=max(rss) if rss else None,
        rss_growth_mb=max(rss) - rss[0] if rss else None,
        attributed_error_sources=tuple(item.value for item in sources),
    )


def render_markdown(report: BenchmarkReport) -> str:
    """Render a concise baseline report without inventing missing evidence."""

    status = "PUBLISHABLE" if report.publishable else "DRAFT — NOT PUBLISHABLE"
    lines = [
        f"# Pose pipeline baseline: {report.benchmark_name} {report.benchmark_version}",
        "",
        f"Status: **{status}**",
        "",
        f"Evidence: `{report.evidence_status}`. Generated: {report.generated_at}.",
        "",
    ]
    if report.validation_issues or report.publication_issues:
        lines.extend(["## Blocking issues", ""])
        lines.extend(
            f"- {issue}"
            for issue in (*report.validation_issues, *report.publication_issues)
        )
        lines.append("")
    lines.extend(
        [
            "## Per-video backend results",
            "",
            "| Video | Backend | Exercise | View | Device | Track failure | "
            "Jitter NME | "
            "Angle SD° | Reference NME | Angle MAE° | p50 ms | p95 ms | "
            "Peak RSS MB | Attribution |",
            "|---|---|---|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---|",
        ]
    )
    for item in report.runs:
        lines.append(
            "| "
            + " | ".join(
                [
                    item.video_id,
                    item.backend_id,
                    item.exercise_id,
                    item.viewpoint,
                    item.device_model,
                    _format(item.tracking_failure_rate),
                    _format(item.stationary_keypoint_jitter_nme),
                    _format(item.stationary_joint_angle_sd_degrees),
                    _format(item.reference_keypoint_nme),
                    _format(item.reference_joint_angle_mae_degrees),
                    _format(item.inference_p50_ms),
                    _format(item.inference_p95_ms),
                    _format(item.peak_rss_mb),
                    ", ".join(item.attributed_error_sources) or "none",
                ]
            )
            + " |"
        )
    lines.extend(
        [
            "",
            "## Viewpoint and device strata",
            "",
            "| Backend | Dimension | Value | Videos | Pose absence | Track "
            "failure | Jitter NME | Angle SD° | Reference NME | Angle MAE° | "
            "p50 ms | p95 ms | Peak RSS MB |",
            "|---|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|",
        ]
    )
    for stratum in report.strata:
        lines.append(
            "| "
            + " | ".join(
                [
                    stratum.backend_id,
                    stratum.dimension,
                    stratum.value,
                    str(stratum.videos),
                    _format(stratum.pose_absence_rate),
                    _format(stratum.tracking_failure_rate),
                    _format(stratum.stationary_keypoint_jitter_nme),
                    _format(stratum.stationary_joint_angle_sd_degrees),
                    _format(stratum.reference_keypoint_nme),
                    _format(stratum.reference_joint_angle_mae_degrees),
                    _format(stratum.inference_p50_ms),
                    _format(stratum.inference_p95_ms),
                    _format(stratum.peak_rss_mb),
                ]
            )
            + " |"
        )
    lines.extend(
        [
            "",
            "## Interpretation guardrails",
            "",
            "Stationary jitter and angle SD are measured only inside human-labeled "
            "stable intervals. Reference NME and angle MAE require independently "
            "annotated reference keypoints; an offline model is not treated as "
            "ground truth. Runtime excludes configured warm-up frames, while RSS "
            "is sampled from the full process. Error attribution is evidence-gated "
            "and may remain unresolved.",
            "",
        ]
    )
    return "\n".join(lines)


def _stationary_stability(
    trace: PoseTrace,
    video: BenchmarkVideo,
    *,
    confidence_threshold: float,
    required: tuple[LandmarkName, ...],
) -> tuple[float | None, float | None]:
    residuals: list[float] = []
    angle_deviations: list[float] = []
    for interval in video.stable_intervals:
        poses = [
            pose
            for frame in trace.frames
            if interval.start_ms <= frame.timestamp_ms < interval.end_ms
            and (pose := _select_pose(frame)) is not None
        ]
        scales = [scale for pose in poses if (scale := _torso_scale(pose)) is not None]
        if not scales:
            continue
        scale = statistics.median(scales)
        for name in required:
            points = [
                pose.landmarks[name]
                for pose in poses
                if name in pose.landmarks
                and pose.landmarks[name].confidence >= confidence_threshold
            ]
            if len(points) < 2:
                continue
            median_x = statistics.median(point.x for point in points)
            median_y = statistics.median(point.y for point in points)
            residuals.extend(
                math.hypot(point.x - median_x, point.y - median_y) / scale
                for point in points
            )
        for spec in ANGLE_SPECS.values():
            values = [
                value
                for pose in poses
                if (value := _pose_angle(pose, spec, confidence_threshold)) is not None
            ]
            if len(values) >= 2:
                angle_deviations.append(statistics.pstdev(values))
    jitter = (
        math.sqrt(statistics.fmean(value * value for value in residuals))
        if residuals
        else None
    )
    return jitter, _mean(angle_deviations)


def _reference_errors(
    trace: PoseTrace,
    reference: PoseTrace | None,
    *,
    confidence_threshold: float,
    tolerance_ms: int,
    required: tuple[LandmarkName, ...],
) -> tuple[float | None, float | None]:
    if reference is None:
        return None, None
    point_errors: list[float] = []
    angle_errors: list[float] = []
    for reference_frame in reference.frames:
        candidates = [
            frame
            for frame in trace.frames
            if abs(frame.timestamp_ms - reference_frame.timestamp_ms) <= tolerance_ms
        ]
        if not candidates:
            continue
        frame = min(
            candidates,
            key=lambda item: abs(item.timestamp_ms - reference_frame.timestamp_ms),
        )
        predicted_pose = _select_pose(frame)
        expected_pose = _select_pose(reference_frame)
        if predicted_pose is None or expected_pose is None:
            continue
        scale = _torso_scale(expected_pose)
        if scale is None:
            continue
        for name in required:
            predicted = predicted_pose.landmarks.get(name)
            expected = expected_pose.landmarks.get(name)
            if (
                predicted is None
                or expected is None
                or predicted.confidence < confidence_threshold
                or expected.confidence < confidence_threshold
            ):
                continue
            point_errors.append(
                math.hypot(predicted.x - expected.x, predicted.y - expected.y) / scale
            )
        for spec in ANGLE_SPECS.values():
            predicted_angle = _pose_angle(predicted_pose, spec, confidence_threshold)
            expected_angle = _pose_angle(expected_pose, spec, confidence_threshold)
            if predicted_angle is not None and expected_angle is not None:
                angle_errors.append(abs(predicted_angle - expected_angle))
    return _mean(point_errors), _mean(angle_errors)


def _attribute_errors(
    video: BenchmarkVideo,
    diagnostics: PipelineDiagnostics | None,
    *,
    tracking_failure_rate: float,
    reference_nme: float | None,
    jitter: float | None,
    thresholds: AttributionThresholds,
) -> tuple[ErrorSource, ...]:
    sources: list[ErrorSource] = []
    if not video.camera_setup_valid:
        sources.append(ErrorSource.CAMERA_SETUP)
    if video.annotation_confidence < thresholds.annotation_confidence or (
        video.inter_rater_agreement is not None
        and video.inter_rater_agreement < thresholds.inter_rater_agreement
    ):
        sources.append(ErrorSource.AMBIGUOUS_LABELS)
    pose_failed = (
        tracking_failure_rate > thresholds.tracking_failure_rate
        or (reference_nme is not None and reference_nme > thresholds.keypoint_nme)
        or (jitter is not None and jitter > thresholds.stationary_jitter_nme)
    )
    if pose_failed:
        sources.append(ErrorSource.POSE_ESTIMATION)
    if diagnostics is not None and diagnostics.has_temporal_error:
        if diagnostics.threshold_sweep_improved:
            sources.append(ErrorSource.INCORRECT_THRESHOLDS)
        elif not sources:
            sources.append(ErrorSource.TEMPORAL_LOGIC)
        else:
            sources.append(ErrorSource.UNRESOLVED)
    return tuple(sources)


def _tracking_events(poses: list[TracePose | None]) -> tuple[int, int]:
    fragments = 0
    switches = 0
    seen_pose = False
    previous_present = False
    previous_track: str | None = None
    for pose in poses:
        present = pose is not None
        if present and seen_pose and not previous_present:
            fragments += 1
        if pose is not None:
            if previous_track is not None and pose.track_id != previous_track:
                switches += 1
            previous_track = pose.track_id
            seen_pose = True
        previous_present = present
    return fragments, switches


def _select_pose(frame: TraceFrame) -> TracePose | None:
    if not frame.poses:
        return None
    return next(
        (pose for pose in frame.poses if pose.track_id == "primary"), frame.poses[0]
    )


def _torso_scale(pose: TracePose) -> float | None:
    names = (
        LandmarkName.LEFT_SHOULDER,
        LandmarkName.RIGHT_SHOULDER,
        LandmarkName.LEFT_HIP,
        LandmarkName.RIGHT_HIP,
    )
    if any(name not in pose.landmarks for name in names):
        return None
    left_shoulder, right_shoulder, left_hip, right_hip = (
        pose.landmarks[name] for name in names
    )
    shoulder = (
        (left_shoulder.x + right_shoulder.x) / 2,
        (left_shoulder.y + right_shoulder.y) / 2,
    )
    hip = (
        (left_hip.x + right_hip.x) / 2,
        (left_hip.y + right_hip.y) / 2,
    )
    scale = math.dist(shoulder, hip)
    return scale if scale > 1e-9 else None


def _pose_angle(
    pose: TracePose,
    spec: tuple[LandmarkName, LandmarkName, LandmarkName],
    confidence_threshold: float,
) -> float | None:
    if any(
        name not in pose.landmarks
        or pose.landmarks[name].confidence < confidence_threshold
        for name in spec
    ):
        return None
    try:
        first, vertex, last = (pose.landmarks[name] for name in spec)
        return angle_degrees(first, vertex, last)
    except ValueError:
        return None


def _validate_files(
    manifest: PoseBenchmarkManifest, root: Path, require_videos: bool
) -> tuple[str, ...]:
    issues: list[str] = []
    for video in manifest.videos:
        path = root / video.video_path
        if require_videos and not path.is_file():
            issues.append(f"missing video: {video.video_path}")
        elif require_videos and _sha256(path) != video.video_sha256:
            issues.append(f"video checksum mismatch: {video.video_path}")
        paths = [run.trace_path for run in video.runs]
        if video.reference_trace_path is not None:
            paths.append(video.reference_trace_path)
        for relative in paths:
            if not (root / relative).is_file():
                issues.append(f"missing trace: {relative}")
    return tuple(issues)


def _trace_metadata_issues(
    video: BenchmarkVideo, trace: PoseTrace, *, reference: bool = False
) -> tuple[str, ...]:
    label = "reference" if reference else trace.backend_id
    issues: list[str] = []
    if trace.image_width != video.width_px or trace.image_height != video.height_px:
        issues.append(f"image dimensions mismatch for {video.video_id}/{label}")
    if trace.mirrored != video.mirrored:
        issues.append(f"mirroring mismatch for {video.video_id}/{label}")
    if not reference and trace.model_checksum is None:
        issues.append(f"missing model checksum for {video.video_id}/{label}")
    return tuple(issues)


def _publication_issues(
    manifest: PoseBenchmarkManifest,
    runs: list[RunMetrics],
    families_by_video: dict[str, set[BackendFamily]],
    validation_issues: tuple[str, ...],
) -> tuple[str, ...]:
    issues: list[str] = []
    if validation_issues:
        issues.append("cross-file validation must pass")
    if manifest.evidence_status is not EvidenceStatus.REAL:
        issues.append("evidence_status must be real")
    if len({video.viewpoint for video in manifest.videos}) < 2:
        issues.append("at least two camera viewpoints are required")
    if len({video.device_id for video in manifest.videos}) < 2:
        issues.append("at least two capture devices are required")
    required_families = {BackendFamily.MEDIAPIPE, BackendFamily.OFFLINE_MODEL}
    for video in manifest.videos:
        if not video.stable_intervals:
            issues.append(f"{video.video_id} needs a labeled stable interval")
        if video.reference_trace_path is None:
            issues.append(f"{video.video_id} needs independent reference keypoints")
        families = families_by_video.get(video.video_id, set())
        if not required_families <= families or not (
            {BackendFamily.RTMPOSE, BackendFamily.RTMW} & families
        ):
            issues.append(
                f"{video.video_id} needs MediaPipe, RTMPose/RTMW, and offline runs"
            )
        if any(run.pipeline_diagnostics is None for run in video.runs):
            issues.append(f"{video.video_id} needs pipeline diagnostics for every run")
    if any(
        run.inference_p50_ms is None
        or run.peak_rss_mb is None
        or run.reference_keypoint_nme is None
        for run in runs
    ):
        issues.append("every evaluated run needs runtime, RSS, and reference metrics")
    return tuple(dict.fromkeys(issues))


def _stratify(runs: list[RunMetrics]) -> tuple[StratumMetrics, ...]:
    grouped: dict[tuple[str, str, str], list[RunMetrics]] = defaultdict(list)
    for run in runs:
        grouped[(run.backend_id, "viewpoint", run.viewpoint)].append(run)
        grouped[(run.backend_id, "device", run.device_id)].append(run)
        grouped[(run.backend_id, "exercise", run.exercise_id)].append(run)
        for failure in run.failure_categories or ("none",):
            grouped[(run.backend_id, "failure", failure)].append(run)
    result = []
    for (backend_id, dimension, value), members in sorted(grouped.items()):
        result.append(
            StratumMetrics(
                backend_id=backend_id,
                dimension=dimension,
                value=value,
                videos=len(members),
                pose_absence_rate=statistics.fmean(
                    item.pose_absence_rate for item in members
                ),
                tracking_failure_rate=statistics.fmean(
                    item.tracking_failure_rate for item in members
                ),
                mean_track_fragments=statistics.fmean(
                    item.track_fragments for item in members
                ),
                mean_track_id_switches=statistics.fmean(
                    item.track_id_switches for item in members
                ),
                stationary_keypoint_jitter_nme=_optional_mean(
                    item.stationary_keypoint_jitter_nme for item in members
                ),
                stationary_joint_angle_sd_degrees=_optional_mean(
                    item.stationary_joint_angle_sd_degrees for item in members
                ),
                reference_keypoint_nme=_optional_mean(
                    item.reference_keypoint_nme for item in members
                ),
                reference_joint_angle_mae_degrees=_optional_mean(
                    item.reference_joint_angle_mae_degrees for item in members
                ),
                inference_p50_ms=_optional_mean(
                    item.inference_p50_ms for item in members
                ),
                inference_p95_ms=_optional_mean(
                    item.inference_p95_ms for item in members
                ),
                throughput_fps=_optional_mean(item.throughput_fps for item in members),
                peak_rss_mb=_optional_mean(item.peak_rss_mb for item in members),
                rss_growth_mb=_optional_mean(item.rss_growth_mb for item in members),
            )
        )
    return tuple(result)


def _percentile(values: list[float], percentile: float) -> float | None:
    if not values:
        return None
    ordered = sorted(values)
    return ordered[max(0, math.ceil(len(ordered) * percentile) - 1)]


def _mean(values: list[float]) -> float | None:
    return statistics.fmean(values) if values else None


def _optional_mean(values: Iterable[float | None]) -> float | None:
    present = [value for value in values if value is not None]
    return statistics.fmean(present) if present else None


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def _format(value: float | None) -> str:
    return "—" if value is None else f"{value:.4f}"


def write_report_json(path: Path, report: BenchmarkReport) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        json.dumps(report.as_dict(), indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )
