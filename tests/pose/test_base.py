"""Tests for pose-estimator boundary contracts."""

import numpy as np
import numpy.typing as npt
import pytest

from fitness_coach.domain import CoordinateSpace
from fitness_coach.pose import EstimatorCapabilities, ImageFrame


def test_image_frame_accepts_rgb_uint8_data() -> None:
    data = np.zeros((4, 5, 3), dtype=np.uint8)
    frame = ImageFrame(timestamp_ms=10, data=data, source_id="camera-0")

    assert frame.data is data
    assert frame.data.shape == (4, 5, 3)


@pytest.mark.parametrize(
    ("data", "message"),
    [
        (np.zeros((2, 2, 3), dtype=np.float32), "uint8"),
        (np.zeros((2, 2), dtype=np.uint8), "shape"),
        (np.zeros((2, 2, 4), dtype=np.uint8), "shape"),
        (np.zeros((0, 2, 3), dtype=np.uint8), "must not be empty"),
    ],
)
def test_image_frame_rejects_invalid_image_data(
    data: npt.NDArray[np.generic], message: str
) -> None:
    with pytest.raises(ValueError, match=message):
        ImageFrame(timestamp_ms=0, data=data)  # type: ignore[arg-type]


def test_image_frame_rejects_invalid_metadata() -> None:
    data = np.zeros((1, 1, 3), dtype=np.uint8)
    with pytest.raises(ValueError, match="timestamp_ms"):
        ImageFrame(timestamp_ms=-1, data=data)
    with pytest.raises(ValueError, match="source_id"):
        ImageFrame(timestamp_ms=0, data=data, source_id=" ")


def test_capabilities_are_validated_and_immutable() -> None:
    spaces = {CoordinateSpace.NORMALIZED_IMAGE}
    capabilities = EstimatorCapabilities(
        backend="test",
        max_poses=1,
        coordinate_spaces=spaces,  # type: ignore[arg-type]
        requires_monotonic_timestamps=True,
    )
    spaces.clear()

    assert capabilities.coordinate_spaces == {CoordinateSpace.NORMALIZED_IMAGE}
    with pytest.raises(ValueError, match="backend"):
        EstimatorCapabilities(
            backend="",
            max_poses=1,
            coordinate_spaces=frozenset({CoordinateSpace.NORMALIZED_IMAGE}),
            requires_monotonic_timestamps=True,
        )
    with pytest.raises(ValueError, match="max_poses"):
        EstimatorCapabilities(
            backend="test",
            max_poses=0,
            coordinate_spaces=frozenset({CoordinateSpace.NORMALIZED_IMAGE}),
            requires_monotonic_timestamps=True,
        )
    with pytest.raises(ValueError, match="coordinate_spaces"):
        EstimatorCapabilities(
            backend="test",
            max_poses=1,
            coordinate_spaces=frozenset(),
            requires_monotonic_timestamps=True,
        )
