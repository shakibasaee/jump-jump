"""Tests for extensible metric contracts."""

import pytest

from fitness_coach.domain import (
    BodySide,
    JointAngle,
    MetricUnit,
    MetricValue,
    SessionMetrics,
)


def test_metric_value_is_extensible_and_defensively_copies_tags() -> None:
    tags = {"phase": "bottom"}
    metric = MetricValue(
        name="knee_rom",
        value=82.5,
        unit=MetricUnit.DEGREES,
        side=BodySide.LEFT,
        tags=tags,
    )
    tags.clear()

    assert metric.tags == {"phase": "bottom"}
    with pytest.raises(TypeError):
        metric.tags["phase"] = "standing"


@pytest.mark.parametrize(
    ("kwargs", "message"),
    [
        ({"name": " ", "value": 1.0}, "name"),
        ({"name": "speed", "value": float("inf")}, "finite"),
        ({"name": "speed", "value": 1.0, "timestamp_ms": -1}, "timestamp_ms"),
        ({"name": "speed", "value": 1.0, "tags": {"": "x"}}, "tag key"),
        ({"name": "speed", "value": 1.0, "tags": {"source": ""}}, "tag value"),
    ],
)
def test_metric_value_rejects_invalid_data(
    kwargs: dict[str, object], message: str
) -> None:
    with pytest.raises((TypeError, ValueError), match=message):
        MetricValue(**kwargs)  # type: ignore[arg-type]


def test_joint_angle_converts_to_generic_metric() -> None:
    angle = JointAngle(
        joint="knee",
        degrees=92.5,
        side=BodySide.RIGHT,
        timestamp_ms=100,
        confidence=0.8,
    )

    metric = angle.as_metric()
    assert metric.name == "knee_angle"
    assert metric.value == 92.5
    assert metric.unit is MetricUnit.DEGREES
    assert metric.tags == {"confidence": "0.8"}


@pytest.mark.parametrize(
    ("kwargs", "message"),
    [
        ({"joint": "", "degrees": 90.0}, "joint"),
        ({"joint": "knee", "degrees": -1.0}, "degrees"),
        ({"joint": "knee", "degrees": 361.0}, "degrees"),
        ({"joint": "knee", "degrees": 90.0, "timestamp_ms": -1}, "timestamp_ms"),
        ({"joint": "knee", "degrees": 90.0, "confidence": 1.1}, "confidence"),
    ],
)
def test_joint_angle_rejects_invalid_data(
    kwargs: dict[str, object], message: str
) -> None:
    defaults: dict[str, object] = {
        "side": BodySide.LEFT,
        "timestamp_ms": 0,
    }
    with pytest.raises((TypeError, ValueError), match=message):
        JointAngle(**(defaults | kwargs))  # type: ignore[arg-type]


def test_session_metrics_reports_duration_and_freezes_values() -> None:
    source = [MetricValue(name="rom", value=0.7, unit=MetricUnit.RATIO)]
    session = SessionMetrics(
        session_id="session-1",
        exercise_id="squat",
        started_at_ms=100,
        ended_at_ms=1100,
        repetitions=2,
        sets=1,
        values=source,  # type: ignore[arg-type]
    )
    source.clear()

    assert session.duration_ms == 1000
    assert len(session.values) == 1
    assert (
        SessionMetrics(
            session_id="active", exercise_id="squat", started_at_ms=0
        ).duration_ms
        is None
    )


@pytest.mark.parametrize(
    ("kwargs", "message"),
    [
        ({"session_id": ""}, "session_id"),
        ({"exercise_id": ""}, "exercise_id"),
        ({"started_at_ms": -1}, "started_at_ms"),
        ({"repetitions": -1}, "repetitions"),
        ({"sets": -1}, "sets"),
        ({"started_at_ms": 5, "ended_at_ms": 4}, "must not precede"),
    ],
)
def test_session_metrics_rejects_invalid_data(
    kwargs: dict[str, object], message: str
) -> None:
    defaults: dict[str, object] = {
        "session_id": "session-1",
        "exercise_id": "squat",
        "started_at_ms": 0,
    }
    with pytest.raises((TypeError, ValueError), match=message):
        SessionMetrics(**(defaults | kwargs))  # type: ignore[arg-type]
