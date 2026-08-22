"""Real-video MediaPipe trace extraction with process-level measurements."""

from __future__ import annotations

import ctypes
import hashlib
import importlib
import os
import sys
import time
from pathlib import Path
from typing import Any

from fitness_coach.domain import InferenceDevice, PoseFrame
from fitness_coach.evaluation.pose_schema import (
    BackendFamily,
    PoseTrace,
    TraceFrame,
    TraceLandmark,
    TracePose,
)
from fitness_coach.pose import ImageFrame, MediaPipePoseConfig, MediaPipePoseEstimator


def extract_mediapipe_video(
    video_path: Path,
    model_path: Path,
    *,
    backend_id: str = "mediapipe_lite",
    model_name: str = "MediaPipe Pose Landmarker Lite",
    inference_device: InferenceDevice = InferenceDevice.CPU,
    mirrored: bool = False,
    warmup_frames: int = 10,
) -> PoseTrace:
    """Decode one real video and retain every frame, including failed detections."""

    if not video_path.is_file():
        raise FileNotFoundError(f"video not found: {video_path}")
    cv2 = _load_cv2()
    capture = cv2.VideoCapture(str(video_path))
    if not capture.isOpened():
        raise ValueError(f"cannot decode video: {video_path}")
    fps = float(capture.get(cv2.CAP_PROP_FPS))
    width = int(capture.get(cv2.CAP_PROP_FRAME_WIDTH))
    height = int(capture.get(cv2.CAP_PROP_FRAME_HEIGHT))
    if fps <= 0 or width <= 0 or height <= 0:
        capture.release()
        raise ValueError("video must report positive FPS and dimensions")

    frames: list[TraceFrame] = []
    estimator = MediaPipePoseEstimator.create(
        MediaPipePoseConfig(model_path=model_path)
    )
    try:
        frame_index = 0
        while True:
            success, bgr = capture.read()
            if not success:
                break
            rgb = cv2.cvtColor(bgr, cv2.COLOR_BGR2RGB)
            timestamp_ms = round(frame_index * 1000 / fps)
            started = time.perf_counter_ns()
            poses = estimator.estimate(
                ImageFrame(
                    timestamp_ms=timestamp_ms,
                    data=rgb,
                    source_id=video_path.name,
                )
            )
            inference_ms = (time.perf_counter_ns() - started) / 1_000_000
            frames.append(
                TraceFrame(
                    timestamp_ms=timestamp_ms,
                    inference_ms=inference_ms,
                    process_rss_mb=current_process_rss_mb(),
                    poses=tuple(_trace_pose(pose) for pose in poses),
                )
            )
            frame_index += 1
    finally:
        estimator.close()
        capture.release()
    if not frames:
        raise ValueError("video contains no decodable frames")
    return PoseTrace(
        backend_id=backend_id,
        backend_family=BackendFamily.MEDIAPIPE,
        model_name=model_name,
        model_version="mediapipe-0.10.21",
        model_checksum=_sha256(model_path),
        inference_device=inference_device,
        landmark_schema="mediapipe-pose-33-v1",
        image_width=width,
        image_height=height,
        mirrored=mirrored,
        warmup_frames=min(warmup_frames, len(frames) - 1),
        frames=tuple(frames),
    )


def current_process_rss_mb() -> float | None:
    """Return current process resident memory using platform-native facilities."""

    if sys.platform == "win32":
        return _windows_rss_mb()
    status = Path("/proc/self/statm")
    if status.is_file():
        resident_pages = int(status.read_text(encoding="ascii").split()[1])
        return resident_pages * os.sysconf("SC_PAGE_SIZE") / (1024 * 1024)
    try:
        resource = importlib.import_module("resource")
        usage = resource.getrusage(resource.RUSAGE_SELF)
        divisor = 1024 * 1024 if sys.platform == "darwin" else 1024
        return float(usage.ru_maxrss) / divisor
    except (AttributeError, ModuleNotFoundError, OSError, ValueError):
        return None


def write_trace(path: Path, trace: PoseTrace) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(trace.model_dump_json(indent=2) + "\n", encoding="utf-8")


def _trace_pose(pose: PoseFrame) -> TracePose:
    return TracePose(
        track_id=pose.track_id,
        landmarks={
            name: TraceLandmark(
                x=landmark.x,
                y=landmark.y,
                z=landmark.z,
                confidence=min(landmark.visibility, landmark.presence),
            )
            for name, landmark in pose.landmarks.items()
        },
    )


def _windows_rss_mb() -> float | None:
    class ProcessMemoryCounters(ctypes.Structure):
        _fields_ = [
            ("cb", ctypes.c_ulong),
            ("PageFaultCount", ctypes.c_ulong),
            ("PeakWorkingSetSize", ctypes.c_size_t),
            ("WorkingSetSize", ctypes.c_size_t),
            ("QuotaPeakPagedPoolUsage", ctypes.c_size_t),
            ("QuotaPagedPoolUsage", ctypes.c_size_t),
            ("QuotaPeakNonPagedPoolUsage", ctypes.c_size_t),
            ("QuotaNonPagedPoolUsage", ctypes.c_size_t),
            ("PagefileUsage", ctypes.c_size_t),
            ("PeakPagefileUsage", ctypes.c_size_t),
        ]

    try:
        win_dll = getattr(ctypes, "WinDLL", None)
        if win_dll is None:
            return None
        kernel32 = win_dll("kernel32", use_last_error=True)
        psapi = win_dll("psapi", use_last_error=True)
        kernel32.GetCurrentProcess.restype = ctypes.c_void_p
        psapi.GetProcessMemoryInfo.argtypes = (
            ctypes.c_void_p,
            ctypes.POINTER(ProcessMemoryCounters),
            ctypes.c_ulong,
        )
        psapi.GetProcessMemoryInfo.restype = ctypes.c_int
        counters = ProcessMemoryCounters()
        counters.cb = ctypes.sizeof(counters)
        process = kernel32.GetCurrentProcess()
        success = psapi.GetProcessMemoryInfo(
            process, ctypes.byref(counters), counters.cb
        )
        return counters.WorkingSetSize / (1024 * 1024) if success else None
    except (AttributeError, OSError):
        return None


def _load_cv2() -> Any:
    try:
        return importlib.import_module("cv2")
    except ModuleNotFoundError as error:
        raise RuntimeError(
            "video extraction needs the MediaPipe extra, which provides OpenCV"
        ) from error


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()
