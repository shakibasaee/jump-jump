"""Cross-layer regression tests for the Phase 0.2 movement contract."""

import json
from pathlib import Path
from typing import cast

import pytest
from pydantic import ValidationError

from fitness_coach.catalog import CameraProtocol, Viewpoint
from fitness_coach.dataset.schema import (
    EXERCISE_FORM_ERRORS,
    EXERCISE_PHASES,
    SQUAT_FORM_ERROR_VIEWS,
    CameraView,
    ExerciseProtocolRef,
    TrialAnnotation,
)
from fitness_coach.exercises.push_up.analyzer import (
    REQUIRED_PHASES as PUSH_UP_RUNTIME_STATES,
)
from fitness_coach.exercises.vertical_jump.analyzer import (
    REQUIRED_PHASES as VERTICAL_JUMP_RUNTIME_STATES,
)
from fitness_coach.ml.schema import PredictionProvenance
from fitness_coach.ml.squat_target import (
    SQUAT_ANNOTATION_SCHEMA_VERSION,
    SQUAT_EXERCISE_ID,
    SQUAT_FORM_ERROR_DEFINITIONS,
    SQUAT_FORM_ERROR_LABELS,
    SQUAT_PHASE_LABELS,
    SQUAT_PROTOCOL_VERSION,
)
from fitness_coach.reference_motion import ReferenceMotion

ROOT = Path(__file__).parents[1]


def _json(path: str) -> dict[str, object]:
    return cast(
        dict[str, object],
        json.loads((ROOT / path).read_text(encoding="utf-8")),
    )


def test_squat_target_is_bound_to_persisted_and_cvat_contracts() -> None:
    manifest = _json("dataset/examples/manifest.json")
    trials = cast(list[dict[str, object]], manifest["trials"])
    squat_trial = trials[0]
    cvat = _json("dataset/cvat/labels-squat-v2.json")
    phase_values = cast(list[str], cvat["phase_values"])
    form_error_definitions = cast(dict[str, object], cvat["form_error_definitions"])

    assert SQUAT_EXERCISE_ID == "squat"
    assert SQUAT_PROTOCOL_VERSION == "1.0.0"
    assert SQUAT_ANNOTATION_SCHEMA_VERSION == 2
    assert TrialAnnotation.model_fields["schema_version"].default == 2
    assert squat_trial["protocol"] == {
        "exercise_id": SQUAT_EXERCISE_ID,
        "protocol_version": SQUAT_PROTOCOL_VERSION,
    }
    assert tuple(phase_values) == SQUAT_PHASE_LABELS
    assert tuple(form_error_definitions) == SQUAT_FORM_ERROR_LABELS
    assert EXERCISE_PHASES["squat"] == frozenset(SQUAT_PHASE_LABELS)
    assert EXERCISE_FORM_ERRORS["squat"] == frozenset(SQUAT_FORM_ERROR_LABELS)
    assert {
        item.label: frozenset(item.required_views)
        for item in SQUAT_FORM_ERROR_DEFINITIONS
    } == SQUAT_FORM_ERROR_VIEWS
    assert "good_form" not in EXERCISE_FORM_ERRORS["squat"]


def test_capture_and_presentation_view_namespaces_do_not_coerce() -> None:
    assert {item.value for item in CameraView} == {
        "front",
        "front_oblique",
        "side_left",
        "side_right",
        "rear",
        "rear_oblique",
        "unknown",
    }
    assert {item.value for item in Viewpoint} == {"front", "side", "three_quarter"}
    with pytest.raises(ValueError):
        CameraView("three_quarter")
    with pytest.raises(ValueError):
        Viewpoint("front_oblique")


def test_protocol_and_schema_versions_remain_distinct() -> None:
    protocol = ExerciseProtocolRef(
        exercise_id=SQUAT_EXERCISE_ID,
        protocol_version=SQUAT_PROTOCOL_VERSION,
    )
    provenance = PredictionProvenance(
        model_id="squat_model",
        model_version="1.0.0",
        feature_schema_version=2,
        protocol_version=SQUAT_PROTOCOL_VERSION,
        dataset_version="0.1.0",
    )

    assert protocol.protocol_version == "1.0.0"
    assert provenance.feature_schema_version == 2
    assert provenance.protocol_version == "1.0.0"
    with pytest.raises(ValidationError):
        ExerciseProtocolRef(exercise_id="squat", protocol_version=1)
    with pytest.raises(ValidationError):
        CameraProtocol(
            protocol_version="1.0.0",
            supported_views=(Viewpoint.SIDE,),
            preferred_view=Viewpoint.SIDE,
            camera_height_instruction="At hip height.",
            distance_instruction="Step back.",
            framing_instruction="Keep the body visible.",
        )
    assert ReferenceMotion.model_fields["schema_version"].default == 1
    assert ReferenceMotion.model_fields["protocol_version"].annotation is int


def test_push_up_runtime_and_annotation_namespaces_are_not_equivalent() -> None:
    assert (
        frozenset({"ready", "descending", "bottom", "ascending", "locked_out"})
        == PUSH_UP_RUNTIME_STATES
    )
    assert EXERCISE_PHASES["push_up"] == frozenset(
        {"high_plank", "descent", "bottom", "ascent"}
    )
    assert EXERCISE_PHASES["push_up"] != PUSH_UP_RUNTIME_STATES
    assert {"bottom"} == PUSH_UP_RUNTIME_STATES & EXERCISE_PHASES["push_up"]


def test_vertical_jump_runtime_state_cannot_stand_in_for_annotation_phases() -> None:
    assert (
        frozenset({"calibrating", "ready", "jumping", "landed"})
        == VERTICAL_JUMP_RUNTIME_STATES
    )
    assert EXERCISE_PHASES["vertical_jump"] == frozenset(
        {"ready", "countermovement", "propulsion", "flight", "landing", "recovery"}
    )
    assert EXERCISE_PHASES["vertical_jump"] != VERTICAL_JUMP_RUNTIME_STATES
    assert {"ready"} == (
        VERTICAL_JUMP_RUNTIME_STATES & EXERCISE_PHASES["vertical_jump"]
    )
