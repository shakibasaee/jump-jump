"""Strict persisted dataset contract tests."""

import json
from pathlib import Path

import pytest
from pydantic import ValidationError

from fitness_coach.dataset.schema import (
    DatasetManifest,
    TimeSpan,
    TrialAnnotation,
    TrialRecord,
    validate_identifier,
)

ROOT = Path(__file__).parents[2]
EXAMPLE = ROOT / "dataset" / "examples"


def manifest_data() -> dict[str, object]:
    return json.loads((EXAMPLE / "manifest.json").read_text(encoding="utf-8"))


def annotation_data() -> dict[str, object]:
    return json.loads(
        (EXAMPLE / "annotations" / "trial001-rater-a.json").read_text(encoding="utf-8")
    )


def test_example_contracts_are_valid() -> None:
    manifest = DatasetManifest.model_validate(manifest_data())
    annotation = TrialAnnotation.model_validate(annotation_data())

    assert len(manifest.participants) == 4
    assert annotation.reps[0].rep_index == 1
    assert validate_identifier("participant_01")
    assert not validate_identifier("01")


def test_time_span_and_dataset_paths_are_strict() -> None:
    with pytest.raises(ValidationError, match="end_ms must be greater"):
        TimeSpan(start_ms=100, end_ms=100)

    trial = manifest_data()["trials"][0]  # type: ignore[index]
    assert isinstance(trial, dict)
    trial["video_path"] = "../private/video.mp4"
    with pytest.raises(ValidationError, match="cannot traverse"):
        TrialRecord.model_validate(trial)


@pytest.mark.parametrize(
    ("mutation", "message"),
    [
        ("duplicate_participant", "participant identifiers must be unique"),
        ("unknown_participant", "unknown participant"),
        ("unknown_session", "unknown session"),
        ("withdrawn", "withdrawn participants cannot have trials"),
    ],
)
def test_manifest_rejects_invalid_references(mutation: str, message: str) -> None:
    data = manifest_data()
    participants = data["participants"]
    sessions = data["sessions"]
    trials = data["trials"]
    assert isinstance(participants, list)
    assert isinstance(sessions, list)
    assert isinstance(trials, list)
    if mutation == "duplicate_participant":
        participants[1]["participant_id"] = "p001"
    elif mutation == "unknown_participant":
        sessions[0]["participant_id"] = "p999"
    elif mutation == "unknown_session":
        trials[0]["session_id"] = "session999"
    else:
        participants[0]["consent_status"] = "withdrawn"

    with pytest.raises(ValidationError, match=message):
        DatasetManifest.model_validate(data)


@pytest.mark.parametrize(
    ("mutation", "message"),
    [
        ("duplicate_rep", "rep indexes must be unique"),
        ("valid_reason", "valid trials cannot have validity reasons"),
        ("missing_reason", "need validity reasons"),
        ("unknown_rep", "references an unknown rep"),
    ],
)
def test_annotation_rejects_inconsistent_state(mutation: str, message: str) -> None:
    data = annotation_data()
    if mutation == "duplicate_rep":
        data["reps"][1]["rep_index"] = 1  # type: ignore[index]
    elif mutation == "valid_reason":
        data["validity_reasons"] = ["occlusion"]
    elif mutation == "missing_reason":
        data["trial_validity"] = "abstain"
    else:
        data["phases"][0]["rep_index"] = 99  # type: ignore[index]

    with pytest.raises(ValidationError, match=message):
        TrialAnnotation.model_validate(data)
