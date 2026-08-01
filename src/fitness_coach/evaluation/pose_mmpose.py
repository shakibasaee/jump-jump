"""Optional MMPose RTMPose/RTMW/ViTPose real-video trace exporter."""

from __future__ import annotations

import hashlib
import importlib
import time
from collections.abc import Iterator, Mapping, Sequence
from pathlib import Path
from typing import Any, cast

from fitness_coach.domain import InferenceDevice, LandmarkName
from fitness_coach.evaluation.pose_schema import (
    BackendFamily,
    PoseTrace,
    TraceFrame,
    TraceLandmark,
    TracePose,
)
from fitness_coach.evaluation.pose_video import current_process_rss_mb

COCO_KEYPOINT_NAMES = (
    LandmarkName.NOSE,
    LandmarkName.LEFT_EYE,
    LandmarkName.RIGHT_EYE,
    LandmarkName.LEFT_EAR,
    LandmarkName.RIGHT_EAR,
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
)


def extract_mmpose_video(
    video_path: Path,
    *,
    pose2d: str,
    checkpoint: Path,
    backend_id: str,
    backend_family: BackendFamily,
    model_name: str,
    model_version: str,
    device: str,
    mirrored: bool = False,
    warmup_frames: int = 10,
) -> PoseTrace:
    """Run the official MMPose inferencer and map its COCO body keypoints."""

    if backend_family not in {
        BackendFamily.RTMPOSE,
        BackendFamily.RTMW,
        BackendFamily.OFFLINE_MODEL,
    }:
        raise ValueError("MMPose family must be RTMPose, RTMW, or offline_model")
    if not video_path.is_file():
        raise FileNotFoundError(f"video not found: {video_path}")
    if not checkpoint.is_file():
        raise FileNotFoundError(f"checkpoint not found: {checkpoint}")
    cv2 = importlib.import_module("cv2")
    capture = cv2.VideoCapture(str(video_path))
    fps = float(capture.get(cv2.CAP_PROP_FPS))
    width = int(capture.get(cv2.CAP_PROP_FRAME_WIDTH))
    height = int(capture.get(cv2.CAP_PROP_FRAME_HEIGHT))
    capture.release()
    if fps <= 0 or width <= 0 or height <= 0:
        raise ValueError("video must report positive FPS and dimensions")
    try:
        api = importlib.import_module("mmpose.apis")
    except ModuleNotFoundError as error:
        raise RuntimeError(
            "install MMPose in an isolated benchmark environment"
        ) from error
    inferencer = api.MMPoseInferencer(
        pose2d=pose2d,
        pose2d_weights=str(checkpoint.resolve()),
        device=device,
    )
    generator = cast(Iterator[Mapping[str, Any]], inferencer(str(video_path)))
    frames: list[TraceFrame] = []
    frame_index = 0
    while True:
        started = time.perf_counter_ns()
        try:
            result = next(generator)
        except StopIteration:
            break
        elapsed_ms = (time.perf_counter_ns() - started) / 1_000_000
        predictions = _frame_predictions(result)
        frames.append(
            TraceFrame(
                timestamp_ms=round(frame_index * 1000 / fps),
                inference_ms=elapsed_ms,
                process_rss_mb=current_process_rss_mb(),
                poses=map_mmpose_instances(predictions, width=width, height=height),
            )
        )
        frame_index += 1
    if not frames:
        raise ValueError("MMPose returned no video frames")
    return PoseTrace(
        backend_id=backend_id,
        backend_family=backend_family,
        model_name=model_name,
        model_version=model_version,
        model_checksum=_sha256(checkpoint),
        inference_device=_inference_device(device),
        landmark_schema="coco-body-17-to-canonical-v1",
        image_width=width,
        image_height=height,
        mirrored=mirrored,
        warmup_frames=min(warmup_frames, len(frames) - 1),
        frames=tuple(frames),
    )


def map_mmpose_instances(
    instances: Sequence[Mapping[str, Any]], *, width: int, height: int
) -> tuple[TracePose, ...]:
    """Normalize one official Inferencer prediction list to canonical poses."""

    if width <= 0 or height <= 0:
        raise ValueError("image dimensions must be positive")
    poses: list[TracePose] = []
    for pose_index, instance in enumerate(instances):
        keypoints = instance.get("keypoints")
        scores = instance.get("keypoint_scores")
        if not isinstance(keypoints, Sequence) or len(keypoints) < len(
            COCO_KEYPOINT_NAMES
        ):
            continue
        if not isinstance(scores, Sequence) or len(scores) < len(COCO_KEYPOINT_NAMES):
            continue
        landmarks = {
            name: TraceLandmark(
                x=float(point[0]) / width,
                y=float(point[1]) / height,
                confidence=max(0.0, min(1.0, float(score))),
            )
            for name, point, score in zip(
                COCO_KEYPOINT_NAMES, keypoints, scores, strict=False
            )
            if isinstance(point, Sequence) and len(point) >= 2
        }
        if len(landmarks) != len(COCO_KEYPOINT_NAMES):
            continue
        poses.append(
            TracePose(
                track_id="primary" if pose_index == 0 else f"pose_{pose_index:03d}",
                landmarks=landmarks,
            )
        )
    return tuple(poses)


def _frame_predictions(result: Mapping[str, Any]) -> Sequence[Mapping[str, Any]]:
    predictions = result.get("predictions")
    if not isinstance(predictions, Sequence) or not predictions:
        return ()
    first = predictions[0]
    if not isinstance(first, Sequence):
        return ()
    return tuple(item for item in first if isinstance(item, Mapping))


def _inference_device(value: str) -> InferenceDevice:
    lowered = value.lower()
    if lowered.startswith("cuda") or lowered.startswith("mps"):
        return InferenceDevice.GPU
    return InferenceDevice.CPU if lowered.startswith("cpu") else InferenceDevice.UNKNOWN


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()
