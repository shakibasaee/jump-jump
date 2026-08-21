"""Strict exercise-presentation content and local media integrity tests."""

import json
from pathlib import Path

import pytest
from pydantic import ValidationError

from fitness_coach.catalog import CameraProtocol, ExerciseContent, Viewpoint
from fitness_coach.catalog.content import load_content_directory
from fitness_coach.config import DEFAULT_EXERCISE_CONTENT_DIRECTORY


def test_packaged_content_is_complete_and_verified() -> None:
    content = load_content_directory(DEFAULT_EXERCISE_CONTENT_DIRECTORY)

    assert [item.exercise_id for item in content] == [
        "push_up",
        "squat",
        "vertical_jump",
    ]
    assert all(item.demonstrations[0].ownership == "owned" for item in content)
    assert all(item.camera.floor_visible for item in content)
    assert all(item.demonstrations[0].duration_ms == 4000 for item in content)


def test_content_rejects_camera_and_media_contract_mismatches() -> None:
    with pytest.raises(ValidationError, match="preferred_view"):
        CameraProtocol(
            protocol_version=1,
            supported_views=(Viewpoint.SIDE,),
            preferred_view=Viewpoint.FRONT,
            camera_height_instruction="At hip height.",
            distance_instruction="Step back.",
            framing_instruction="Keep the body visible.",
        )

    payload = json.loads(
        (DEFAULT_EXERCISE_CONTENT_DIRECTORY / "squat.json").read_text(encoding="utf-8")
    )
    payload["demonstrations"][0]["protocol_version"] = 2
    with pytest.raises(ValidationError, match="protocol version"):
        ExerciseContent.model_validate(payload)


def test_loader_rejects_media_checksum_tampering(tmp_path: Path) -> None:
    source = DEFAULT_EXERCISE_CONTENT_DIRECTORY / "squat.json"
    content_directory = tmp_path / "content"
    content_directory.mkdir()
    target = content_directory / "squat.json"
    target.write_text(source.read_text(encoding="utf-8"), encoding="utf-8")
    media_root = tmp_path / "web"
    media_path = media_root / "media"
    media_path.mkdir(parents=True)
    (media_path / "squat_reference_v1.webm").write_bytes(b"altered")

    with pytest.raises(ValueError, match="checksum"):
        load_content_directory(content_directory, media_root=media_root)
