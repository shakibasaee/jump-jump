"""Tests for strict exercise configuration models."""

from collections.abc import Mapping

import pytest
from pydantic import ValidationError

from fitness_coach.domain import LandmarkName
from fitness_coach.exercises import ExerciseSpec


def valid_data() -> dict[str, object]:
    return {
        "exercise_id": "test_move",
        "display_name": "Test Move",
        "version": 1,
        "required_landmarks": ["left_hip", "right_hip"],
        "initial_phase": "ready",
        "phases": [{"phase_id": "ready"}, {"phase_id": "active"}],
        "transitions": [
            {
                "from_phase": "ready",
                "to_phase": "active",
                "conditions": [
                    {"metric": "hip_angle", "operator": "lte", "threshold": 90}
                ],
            }
        ],
        "metrics": [{"name": "hip_angle", "calculator": "joint_angle"}],
        "tags": ["test"],
    }


def test_spec_validates_and_converts_to_domain() -> None:
    spec = ExerciseSpec.model_validate(valid_data())
    definition = spec.to_domain()

    assert definition.exercise_id == "test_move"
    assert definition.required_landmarks == {
        LandmarkName.LEFT_HIP,
        LandmarkName.RIGHT_HIP,
    }
    assert definition.phase_ids == ("ready", "active")


@pytest.mark.parametrize(
    ("changes", "message"),
    [
        ({"schema_version": 2}, "schema_version"),
        ({"exercise_id": "Not Valid"}, "exercise_id"),
        ({"phases": [{"phase_id": "ready"}, {"phase_id": "ready"}]}, "unique"),
        ({"initial_phase": "missing"}, "initial_phase"),
        (
            {
                "transitions": [
                    {
                        "from_phase": "missing",
                        "to_phase": "active",
                        "conditions": [
                            {"metric": "hip_angle", "operator": "lte", "threshold": 90}
                        ],
                    }
                ]
            },
            "from_phase",
        ),
        (
            {
                "transitions": [
                    {
                        "from_phase": "ready",
                        "to_phase": "missing",
                        "conditions": [
                            {"metric": "hip_angle", "operator": "lte", "threshold": 90}
                        ],
                    }
                ]
            },
            "to_phase",
        ),
        ({"required_landmarks": ["left_hip", "left_hip"]}, "must be unique"),
        (
            {
                "metrics": [
                    {"name": "angle", "calculator": "joint_angle"},
                    {"name": "angle", "calculator": "joint_angle"},
                ]
            },
            "metric names",
        ),
        ({"tags": ["test", "test"]}, "tags must be unique"),
        (
            {
                "coaching_rules": [
                    {
                        "rule_id": "posture",
                        "message": "Correct posture",
                        "phases": ["missing"],
                        "conditions": [
                            {"metric": "hip_angle", "operator": "gt", "threshold": 20}
                        ],
                    }
                ]
            },
            "configured phases",
        ),
        (
            {
                "coaching_rules": [
                    {
                        "rule_id": "same",
                        "message": "First",
                        "conditions": [
                            {"metric": "hip_angle", "operator": "gt", "threshold": 20}
                        ],
                    },
                    {
                        "rule_id": "same",
                        "message": "Second",
                        "conditions": [
                            {"metric": "hip_angle", "operator": "lt", "threshold": 20}
                        ],
                    },
                ]
            },
            "rule identifiers",
        ),
        ({"unexpected": True}, "Extra inputs"),
    ],
)
def test_spec_rejects_invalid_graph(
    changes: Mapping[str, object], message: str
) -> None:
    with pytest.raises(ValidationError, match=message):
        ExerciseSpec.model_validate(valid_data() | dict(changes))


def test_transition_requires_at_least_one_condition() -> None:
    data = valid_data()
    data["transitions"] = [
        {"from_phase": "ready", "to_phase": "active", "conditions": []}
    ]

    with pytest.raises(ValidationError, match="conditions"):
        ExerciseSpec.model_validate(data)
