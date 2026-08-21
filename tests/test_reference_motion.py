import json
from pathlib import Path

import pytest

from fitness_coach.reference_motion import (
    ReferenceMotion,
    ReferenceMotionRegistry,
    build_reference_motion,
    file_checksum,
    load_reference_motion,
    load_reference_motion_directory,
)


def payload() -> dict[str, object]:
    return {
        "reference_motion_id": "squat_reference_v1",
        "exercise_id": "squat",
        "protocol_version": 1,
        "viewpoint": "side",
        "source_checksum_sha256": "a" * 64,
        "artifact_checksum_sha256": "0" * 64,
        "estimator": {"name": "manual", "version": "1"},
        "licensing_review_id": "license_squat_v1",
        "review_status": "reviewed",
        "observable_joints": ["left_hip"],
        "frames": [
            {
                "timestamp_ms": 1,
                "landmarks": {
                    "left_hip": {"x": 0.5, "y": 0.5, "z": 0, "confidence": 1}
                },
            }
        ],
        "phases": [{"phase_id": "standing", "start_ms": 0, "end_ms": 1}],
        "repetition_boundaries_ms": [0],
        "acceptable_metrics": [
            {"name": "knee_angle", "lower": 80, "upper": 180, "weight": 1}
        ],
    }


def test_builder_is_reproducible_and_records_checksum(tmp_path: Path) -> None:
    source, output = tmp_path / "trace.json", tmp_path / "artifact.json"
    source.write_text(json.dumps(payload()), encoding="utf-8")
    first = build_reference_motion(source, output)
    second = build_reference_motion(source, output)
    assert first.artifact_checksum_sha256 == second.artifact_checksum_sha256
    assert json.loads(output.read_text(encoding="utf-8"))["review_status"] == "reviewed"
    assert load_reference_motion(output) == second


def test_reference_rejects_invalid_phase_timing() -> None:
    broken = payload()
    broken["phases"] = [{"phase_id": "standing", "start_ms": 1, "end_ms": 1}]
    with pytest.raises(ValueError, match="phase marker"):
        ReferenceMotion.model_validate(broken)


def test_loader_rejects_tampered_artifact(tmp_path: Path) -> None:
    source, output = tmp_path / "trace.json", tmp_path / "artifact.json"
    source.write_text(json.dumps(payload()), encoding="utf-8")
    build_reference_motion(source, output)
    tampered = json.loads(output.read_text(encoding="utf-8"))
    tampered["licensing_review_id"] = "changed_after_review"
    output.write_text(json.dumps(tampered), encoding="utf-8")

    with pytest.raises(ValueError, match="artifact checksum"):
        load_reference_motion(output)


def test_builder_and_loader_verify_source_media(tmp_path: Path) -> None:
    source_media = tmp_path / "source.webm"
    source_media.write_bytes(b"reviewed source media")
    data = payload()
    data["source_checksum_sha256"] = file_checksum(source_media)
    input_path, output = tmp_path / "trace.json", tmp_path / "artifact.json"
    input_path.write_text(json.dumps(data), encoding="utf-8")

    artifact = build_reference_motion(input_path, output, source_path=source_media)
    assert load_reference_motion(output, source_path=source_media) == artifact

    source_media.write_bytes(b"tampered source media")
    with pytest.raises(ValueError, match="source checksum"):
        load_reference_motion(output, source_path=source_media)


def test_directory_loader_verifies_artifacts_and_duplicate_ids(tmp_path: Path) -> None:
    inputs = tmp_path / "inputs"
    artifacts = tmp_path / "artifacts"
    inputs.mkdir()
    for name, identifier in (("a", "squat_reference_v1"), ("b", "push_up_v1")):
        data = payload()
        data["reference_motion_id"] = identifier
        source = inputs / f"{name}.json"
        source.write_text(json.dumps(data), encoding="utf-8")
        build_reference_motion(source, artifacts / f"{name}.json")

    loaded = load_reference_motion_directory(artifacts)
    registry = ReferenceMotionRegistry(loaded)

    assert [item.reference_motion_id for item in registry.all()] == [
        "push_up_v1",
        "squat_reference_v1",
    ]
    assert registry.get("push_up_v1").exercise_id == "squat"
    with pytest.raises(LookupError, match="not found"):
        registry.get("missing")
