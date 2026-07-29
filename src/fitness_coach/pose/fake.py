"""Deterministic pose estimator for tests and pipeline development."""

from collections.abc import Iterable

from fitness_coach.domain import CoordinateSpace, PoseFrame
from fitness_coach.pose.base import (
    EstimatorCapabilities,
    EstimatorClosedError,
    ImageFrame,
)


class FakePoseEstimator:
    """Return a predetermined result sequence without an ML runtime."""

    def __init__(self, results: Iterable[tuple[PoseFrame, ...]]) -> None:
        self._results = iter(results)
        self._closed = False
        self._capabilities = EstimatorCapabilities(
            backend="fake",
            max_poses=1,
            coordinate_spaces=frozenset(CoordinateSpace),
            requires_monotonic_timestamps=False,
        )

    @property
    def capabilities(self) -> EstimatorCapabilities:
        """Return deterministic fake-backend capabilities."""

        return self._capabilities

    def estimate(self, frame: ImageFrame) -> tuple[PoseFrame, ...]:
        """Return the next configured result, then empty results when exhausted."""

        if self._closed:
            raise EstimatorClosedError("fake estimator is closed")
        try:
            return next(self._results)
        except StopIteration:
            return ()

    def close(self) -> None:
        """Mark the fake estimator closed; repeated calls are safe."""

        self._closed = True

    def __enter__(self) -> "FakePoseEstimator":
        """Return this estimator as a managed resource."""

        return self

    def __exit__(self, *_: object) -> None:
        """Close this estimator at context-manager exit."""

        self.close()

