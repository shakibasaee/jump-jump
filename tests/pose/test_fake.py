"""Tests for the deterministic fake pose estimator."""

import numpy as np
import pytest

from fitness_coach.domain import PoseFrame
from fitness_coach.pose import (
    EstimatorClosedError,
    FakePoseEstimator,
    ImageFrame,
    PoseEstimator,
)


def image(timestamp_ms: int = 0) -> ImageFrame:
    return ImageFrame(
        timestamp_ms=timestamp_ms,
        data=np.zeros((1, 1, 3), dtype=np.uint8),
    )


def test_fake_estimator_returns_sequence_then_empty_results() -> None:
    pose = PoseFrame(timestamp_ms=0, landmarks={})
    estimator = FakePoseEstimator([(pose,)])

    assert isinstance(estimator, PoseEstimator)
    assert estimator.estimate(image()) == (pose,)
    assert estimator.estimate(image(1)) == ()


def test_fake_estimator_context_manager_closes_resource() -> None:
    estimator = FakePoseEstimator([])

    with estimator as managed:
        assert managed.capabilities.backend == "fake"
    estimator.close()
    with pytest.raises(EstimatorClosedError, match="closed"):
        estimator.estimate(image())

