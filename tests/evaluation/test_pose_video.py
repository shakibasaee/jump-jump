"""Real-video trace extraction tests without loading native ML models."""

import ctypes
import sys
from pathlib import Path
from typing import Any

import numpy as np
import pytest

from fitness_coach.domain import Landmark, LandmarkName, PoseFrame
from fitness_coach.evaluation import pose_cli, pose_video
from fitness_coach.evaluation.pose_cli import main
from fitness_coach.evaluation.pose_schema import PoseTrace
from fitness_coach.evaluation.pose_video import (
    current_process_rss_mb,
    extract_mediapipe_video,
    write_trace,
)
from fitness_coach.pose import MediaPipePoseEstimator


class FakeCapture:
    def __init__(
        self,
        frames: list[np.ndarray[Any, np.dtype[np.uint8]]],
        *,
        opened: bool = True,
        fps: float = 30,
    ) -> None:
        self.frames = list(frames)
        self.opened = opened
        self.fps = fps
        self.released = False

    def isOpened(self) -> bool:
        return self.opened

    def get(self, prop: int) -> float:
        return {1: self.fps, 2: 2.0, 3: 2.0}[prop]

    def read(self) -> tuple[bool, np.ndarray[Any, np.dtype[np.uint8]] | None]:
        if not self.frames:
            return False, None
        return True, self.frames.pop(0)

    def release(self) -> None:
        self.released = True


class FakeCV2:
    CAP_PROP_FPS = 1
    CAP_PROP_FRAME_WIDTH = 2
    CAP_PROP_FRAME_HEIGHT = 3
    COLOR_BGR2RGB = 4

    def __init__(self, capture: FakeCapture) -> None:
        self.capture = capture

    def VideoCapture(self, _: str) -> FakeCapture:
        return self.capture

    @staticmethod
    def cvtColor(
        frame: np.ndarray[Any, np.dtype[np.uint8]], _: int
    ) -> np.ndarray[Any, np.dtype[np.uint8]]:
        return frame[..., ::-1].copy()


class FakeEstimator:
    def __init__(self) -> None:
        self.closed = False

    def estimate(self, frame: object) -> tuple[PoseFrame, ...]:
        timestamp = frame.timestamp_ms  # type: ignore[attr-defined]
        landmark = Landmark(name=LandmarkName.NOSE, x=0.5, y=0.25)
        return (
            PoseFrame(
                timestamp_ms=timestamp,
                landmarks={LandmarkName.NOSE: landmark},
            ),
        )

    def close(self) -> None:
        self.closed = True


def test_extract_mediapipe_video_records_frames_runtime_and_rss(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    video = tmp_path / "clip.mp4"
    model = tmp_path / "pose.task"
    video.write_bytes(b"video")
    model.write_bytes(b"model")
    frame = np.zeros((2, 2, 3), dtype=np.uint8)
    capture = FakeCapture([frame, frame])
    estimator = FakeEstimator()
    monkeypatch.setattr(pose_video, "_load_cv2", lambda: FakeCV2(capture))
    monkeypatch.setattr(
        MediaPipePoseEstimator,
        "create",
        lambda _: estimator,
    )
    monkeypatch.setattr(pose_video, "current_process_rss_mb", lambda: 123.0)

    result = extract_mediapipe_video(video, model, warmup_frames=10)

    assert len(result.frames) == 2
    assert result.frames[0].timestamp_ms == 0
    assert result.frames[1].timestamp_ms == 33
    assert result.frames[0].process_rss_mb == 123
    assert result.frames[0].poses[0].landmarks[LandmarkName.NOSE].x == 0.5
    assert result.warmup_frames == 1
    assert estimator.closed and capture.released
    output = tmp_path / "trace.json"
    write_trace(output, result)
    assert output.is_file()


def test_extractor_rejects_missing_unreadable_or_empty_video(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    model = tmp_path / "pose.task"
    model.write_bytes(b"model")
    with pytest.raises(FileNotFoundError, match="video not found"):
        extract_mediapipe_video(tmp_path / "missing.mp4", model)

    video = tmp_path / "clip.mp4"
    video.write_bytes(b"video")
    closed = FakeCapture([], opened=False)
    monkeypatch.setattr(pose_video, "_load_cv2", lambda: FakeCV2(closed))
    with pytest.raises(ValueError, match="cannot decode"):
        extract_mediapipe_video(video, model)

    bad_metadata = FakeCapture([], fps=0)
    monkeypatch.setattr(pose_video, "_load_cv2", lambda: FakeCV2(bad_metadata))
    with pytest.raises(ValueError, match="positive FPS"):
        extract_mediapipe_video(video, model)
    assert bad_metadata.released

    empty = FakeCapture([])
    estimator = FakeEstimator()
    monkeypatch.setattr(pose_video, "_load_cv2", lambda: FakeCV2(empty))
    monkeypatch.setattr(MediaPipePoseEstimator, "create", lambda _: estimator)
    with pytest.raises(ValueError, match="no decodable frames"):
        extract_mediapipe_video(video, model)
    assert estimator.closed and empty.released


def test_rss_probe_and_extract_cli(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    rss = current_process_rss_mb()
    if sys.platform == "win32":
        assert rss is not None and rss > 0
    else:
        assert rss is None or rss > 0
    result = PoseTrace.model_validate(
        {
            "backend_id": "mediapipe_lite",
            "backend_family": "mediapipe",
            "model_name": "MediaPipe",
            "model_version": "1",
            "inference_device": "cpu",
            "landmark_schema": "test-v1",
            "image_width": 2,
            "image_height": 2,
            "mirrored": False,
            "frames": [{"timestamp_ms": 0, "poses": []}],
        }
    )
    monkeypatch.setattr(
        pose_cli, "extract_mediapipe_video", lambda *args, **kwargs: result
    )
    output = tmp_path / "trace.json"
    assert (
        main(
            [
                "extract-mediapipe",
                "video.mp4",
                "--model",
                "model.task",
                "--output",
                str(output),
                "--mirrored",
                "--device",
                "cpu",
            ]
        )
        == 0
    )
    assert output.is_file()
    with pytest.raises(ValueError, match="warmup"):
        main(
            [
                "extract-mediapipe",
                "video.mp4",
                "--model",
                "model.task",
                "--output",
                str(output),
                "--warmup-frames",
                "-1",
            ]
        )


def test_windows_rss_probe_fails_closed_without_windows_loader(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.delattr(ctypes, "WinDLL", raising=False)

    assert pose_video._windows_rss_mb() is None
