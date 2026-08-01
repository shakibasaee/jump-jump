"""Tests for exercise and feedback events."""

import pytest

from fitness_coach.domain import FeedbackEvent, FeedbackSeverity, RepEvent


def test_rep_event_accepts_scored_completed_repetition() -> None:
    event = RepEvent(
        exercise_id="vertical_jump",
        repetition_index=1,
        timestamp_ms=1500,
        duration_ms=600,
        heuristic_form_score=75.0,
    )

    assert event.score == 75.0


@pytest.mark.parametrize(
    ("kwargs", "message"),
    [
        ({"exercise_id": ""}, "exercise_id"),
        ({"repetition_index": 0}, "repetition_index"),
        ({"timestamp_ms": -1}, "timestamp_ms"),
        ({"duration_ms": -1}, "duration_ms"),
        ({"heuristic_form_score": -0.1}, "heuristic_form_score"),
        ({"heuristic_form_score": 100.1}, "heuristic_form_score"),
    ],
)
def test_rep_event_rejects_invalid_data(
    kwargs: dict[str, object], message: str
) -> None:
    defaults: dict[str, object] = {
        "exercise_id": "squat",
        "repetition_index": 1,
        "timestamp_ms": 1,
        "duration_ms": 1,
    }
    with pytest.raises((TypeError, ValueError), match=message):
        RepEvent(**(defaults | kwargs))  # type: ignore[arg-type]


def test_feedback_event_defensively_copies_context() -> None:
    context = {"torso_lean": 42.0}
    event = FeedbackEvent(
        exercise_id="squat",
        rule_id="chest_up",
        message="Keep your chest up",
        severity=FeedbackSeverity.WARNING,
        timestamp_ms=500,
        context=context,
    )
    context.clear()

    assert event.context == {"torso_lean": 42.0}
    with pytest.raises(TypeError):
        event.context["torso_lean"] = 0.0


@pytest.mark.parametrize("field", ["exercise_id", "rule_id", "message"])
def test_feedback_event_requires_text_fields(field: str) -> None:
    values = {
        "exercise_id": "squat",
        "rule_id": "depth",
        "message": "Squat deeper",
        field: " ",
    }
    with pytest.raises(ValueError, match=field):
        FeedbackEvent(
            **values,  # type: ignore[arg-type]
            severity=FeedbackSeverity.INFO,
            timestamp_ms=0,
        )


def test_feedback_event_rejects_negative_timestamp() -> None:
    with pytest.raises(ValueError, match="timestamp_ms"):
        FeedbackEvent(
            exercise_id="squat",
            rule_id="depth",
            message="Squat deeper",
            severity=FeedbackSeverity.INFO,
            timestamp_ms=-1,
        )
