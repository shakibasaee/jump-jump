"""MMPose optional exporter and canonical mapping tests."""

import importlib
from collections.abc import Iterator
from pathlib import Path
from typing import Any, ClassVar

import pytest

from fitness_coach.evaluation import pose_cli, pose_mmpose
from fitness_coach.evaluation.pose_cli import main
from fitness_coach.evaluation.pose_mmpose import (
    COCO_KEYPOINT_NAMES,
    extract_mmpose_video,
    map_mmpose_instances,
)
from fitness_coach.evaluation.pose_schema import BackendFamily, PoseTrace


def instance() -> dict[str, object]:
    return {
        "keypoints": [[float(index), float(index + 1)] for index in range(17)],
        "keypoint_scores": [1.2] * 17,
    }


class FakeCapture:
    def __init__(self, *, fps: float = 30) -> None:
        self.fps = fps
        self.released = False

    def get(self, prop: int) -> float:
        return {1: self.fps, 2: 100.0, 3: 200.0}[prop]

    def release(self) -> None:
        self.released = True


class FakeCV2:
    CAP_PROP_FPS = 1
    CAP_PROP_FRAME_WIDTH = 2
    CAP_PROP_FRAME_HEIGHT = 3

    def __init__(self, capture: FakeCapture) -> None:
        self.capture = capture

    def VideoCapture(self, _: str) -> FakeCapture:
        return self.capture


class FakeInferencer:
    results: ClassVar[list[dict[str, object]]] = [
        {"predictions": [[instance()]]},
        {"predictions": [[]]},
    ]

    def __init__(self, **_: object) -> None:
        pass

    def __call__(self, _: str) -> Iterator[dict[str, object]]:
        return iter(self.results)


def test_mmpose_instance_mapping_normalizes_and_clamps_scores() -> None:
    poses = map_mmpose_instances([instance(), instance()], width=100, height=200)
    assert len(poses) == 2
    assert poses[0].track_id == "primary"
    assert poses[1].track_id == "pose_001"
    assert set(poses[0].landmarks) == set(COCO_KEYPOINT_NAMES)
    assert poses[0].landmarks[COCO_KEYPOINT_NAMES[1]].x == pytest.approx(0.01)
    assert poses[0].landmarks[COCO_KEYPOINT_NAMES[1]].confidence == 1
    assert (
        map_mmpose_instances(
            [{"keypoints": [], "keypoint_scores": []}], width=1, height=1
        )
        == ()
    )
    with pytest.raises(ValueError, match="dimensions"):
        map_mmpose_instances([instance()], width=0, height=1)


def test_extract_mmpose_video_uses_official_result_shape(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    video = tmp_path / "clip.mp4"
    checkpoint = tmp_path / "model.pth"
    video.write_bytes(b"video")
    checkpoint.write_bytes(b"checkpoint")
    capture = FakeCapture()

    def fake_import(name: str) -> Any:
        if name == "cv2":
            return FakeCV2(capture)
        if name == "mmpose.apis":
            return type("API", (), {"MMPoseInferencer": FakeInferencer})
        raise ModuleNotFoundError(name)

    monkeypatch.setattr(importlib, "import_module", fake_import)
    monkeypatch.setattr(pose_mmpose, "current_process_rss_mb", lambda: 50.0)
    result = extract_mmpose_video(
        video,
        pose2d="rtmw-config.py",
        checkpoint=checkpoint,
        backend_id="rtmw_large",
        backend_family=BackendFamily.RTMW,
        model_name="RTMW-l",
        model_version="mmpose-1.3.2",
        device="cuda:0",
        warmup_frames=10,
    )

    assert len(result.frames) == 2
    assert result.frames[0].poses
    assert not result.frames[1].poses
    assert result.frames[0].process_rss_mb == 50
    assert result.inference_device.value == "gpu"
    assert result.warmup_frames == 1
    assert capture.released


def test_mmpose_exporter_validates_inputs_and_environment(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    checkpoint = tmp_path / "model.pth"
    checkpoint.write_bytes(b"checkpoint")

    def invoke(
        video_path: Path, checkpoint_path: Path, family: BackendFamily
    ) -> PoseTrace:
        return extract_mmpose_video(
            video_path,
            pose2d="model",
            checkpoint=checkpoint_path,
            backend_id="backend001",
            backend_family=family,
            model_name="Model",
            model_version="1",
            device="cpu",
        )

    with pytest.raises(ValueError, match="family"):
        invoke(tmp_path / "missing.mp4", checkpoint, BackendFamily.OTHER)
    with pytest.raises(FileNotFoundError, match="video"):
        invoke(tmp_path / "missing.mp4", checkpoint, BackendFamily.RTMPOSE)

    video = tmp_path / "clip.mp4"
    video.write_bytes(b"video")
    with pytest.raises(FileNotFoundError, match="checkpoint"):
        invoke(video, tmp_path / "missing.pth", BackendFamily.RTMPOSE)

    monkeypatch.setattr(
        importlib,
        "import_module",
        lambda name: FakeCV2(FakeCapture(fps=0)) if name == "cv2" else None,
    )
    with pytest.raises(ValueError, match="positive FPS"):
        invoke(video, checkpoint, BackendFamily.RTMPOSE)


def test_extract_mmpose_cli_writes_trace(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    result = PoseTrace.model_validate(
        {
            "backend_id": "rtmw_large",
            "backend_family": "rtmw",
            "model_name": "RTMW-l",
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
        pose_cli, "extract_mmpose_video", lambda *args, **kwargs: result
    )
    output = tmp_path / "trace.json"
    args = [
        "extract-mmpose",
        "video.mp4",
        "--pose2d",
        "config.py",
        "--checkpoint",
        "model.pth",
        "--output",
        str(output),
        "--backend-id",
        "rtmw_large",
        "--family",
        "rtmw",
        "--model-name",
        "RTMW-l",
        "--model-version",
        "1",
    ]
    assert main(args) == 0
    assert output.is_file()
    with pytest.raises(ValueError, match="warmup"):
        main([*args, "--warmup-frames", "-1"])
