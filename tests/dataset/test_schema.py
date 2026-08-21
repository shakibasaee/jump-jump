"""Strict persisted dataset contract tests."""

import json
from pathlib import Path
from typing import cast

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
    return cast(
        dict[str, object],
        json.loads((EXAMPLE / "manifest.json").read_text(encoding="utf-8")),
    )


def annotation_data() -> dict[str, object]:
    return cast(
        dict[str, object],
        json.loads(
            (EXAMPLE / "annotations" / "trial001-rater-a.json").read_text(
                encoding="utf-8"
            )
        ),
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
        ("no_grant", "internal-analysis consent grant"),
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
    elif mutation == "no_grant":
        participants[0]["data_use_grants"] = []
    else:
        participants[0]["consent_status"] = "withdrawn"

    with pytest.raises(ValidationError, match=message):
        DatasetManifest.model_validate(data)


def test_participant_grants_must_be_unique() -> None:
    data = manifest_data()
    participants = data["participants"]
    assert isinstance(participants, list)
    participants[0]["data_use_grants"] = ["internal_analysis", "internal_analysis"]

    with pytest.raises(ValidationError, match="grants must be unique"):
        DatasetManifest.model_validate(data)


@pytest.mark.parametrize(
    ("mutation", "message"),
    [
        ("duplicate_rep", "rep indexes must be unique"),
        ("valid_reason", "valid trials cannot have validity reasons"),
        ("missing_reason", "need validity reasons"),
        ("abstained_labels", "cannot contain movement labels"),
        ("unknown_rep", "references an unknown rep"),
        ("overlap", "rep boundaries cannot overlap"),
        ("outside_rep", "remain inside their rep boundary"),
        ("unknown_form", "cover every active label"),
        ("duplicate_task", "each squat learning task once"),
        ("uncertain_without_reason", "need an abstention reason"),
        ("absent_without_evidence", "need observable evidence"),
    ],
)
def test_annotation_rejects_inconsistent_state(mutation: str, message: str) -> None:
    data = annotation_data()
    if mutation == "duplicate_rep":
        data["reps"][1]["rep_index"] = 1  # type: ignore[index]
    elif mutation == "valid_reason":
        data["validity_reasons"] = ["occlusion"]
    elif mutation == "missing_reason":
        data["trial_validity"] = "invalid"
    elif mutation == "abstained_labels":
        data["trial_validity"] = "uncertain"
        data["validity_reasons"] = ["occlusion"]
        data["task_statuses"][0] = {  # type: ignore[index]
            "task": "trial_validity",
            "state": "uncertain",
            "confidence": 0.5,
            "abstention_reason": "occlusion",
        }
    elif mutation == "overlap":
        data["reps"][1]["span"]["start_ms"] = 2000  # type: ignore[index]
    elif mutation == "outside_rep":
        data["phases"][0]["span"]["start_ms"] = 400  # type: ignore[index]
    elif mutation == "unknown_form":
        data["form_errors"][0]["label"] = "hip_sag"  # type: ignore[index]
    elif mutation == "duplicate_task":
        data["task_statuses"][1]["task"] = "trial_validity"  # type: ignore[index]
    elif mutation == "uncertain_without_reason":
        data["task_statuses"][1]["state"] = "uncertain"  # type: ignore[index]
    elif mutation == "absent_without_evidence":
        del data["form_errors"][1]["observable_evidence"]  # type: ignore[index]
    else:
        data["phases"][0]["rep_index"] = 99  # type: ignore[index]

    with pytest.raises(ValidationError, match=message):
        TrialAnnotation.model_validate(data)
