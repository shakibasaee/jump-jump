"""Camera-quality analysis tests."""

import numpy as np

from fitness_coach.camera_quality import Viewpoint, analyze_camera_quality
from fitness_coach.domain import Landmark, LandmarkName, PoseFrame


def full_pose() -> PoseFrame:
    coordinates = {
        LandmarkName.NOSE: (0.50, 0.10),
        LandmarkName.LEFT_SHOULDER: (0.35, 0.25),
        LandmarkName.RIGHT_SHOULDER: (0.65, 0.25),
        LandmarkName.LEFT_WRIST: (0.25, 0.50),
        LandmarkName.RIGHT_WRIST: (0.75, 0.50),
        LandmarkName.LEFT_HIP: (0.42, 0.52),
        LandmarkName.RIGHT_HIP: (0.58, 0.52),
        LandmarkName.LEFT_KNEE: (0.43, 0.70),
        LandmarkName.RIGHT_KNEE: (0.57, 0.70),
        LandmarkName.LEFT_ANKLE: (0.43, 0.90),
        LandmarkName.RIGHT_ANKLE: (0.57, 0.90),
        LandmarkName.LEFT_HEEL: (0.41, 0.92),
        LandmarkName.RIGHT_HEEL: (0.59, 0.92),
    }
    return PoseFrame(
        timestamp_ms=0,
        landmarks={
            name: Landmark(name=name, x=x, y=y) for name, (x, y) in coordinates.items()
        },
    )


def test_camera_quality_reports_all_requested_observations() -> None:
    grid = np.indices((480, 640)).sum(axis=0) % 2
    image = np.repeat((grid * 255).astype(np.uint8)[:, :, None], 3, axis=2)
    result = analyze_camera_quality(image, full_pose())

    assert result.full_body_visibility == 1
    assert result.viewpoint in {Viewpoint.FRONT, Viewpoint.OBLIQUE}
    assert result.viewpoint_confidence > 0
    assert result.camera_roll_degrees == 0
    assert result.subject_distance is not None
    assert result.resolution_sufficient
    assert result.lighting_score > 0.9
    assert result.blur_score > 0.9
    assert result.floor_visibility == 1
    assert result.acceptable


def test_camera_quality_rejects_invalid_or_insufficient_input() -> None:
    image = np.zeros((100, 100, 3), dtype=np.uint8)
    result = analyze_camera_quality(
        image,
        PoseFrame(timestamp_ms=0, landmarks={}),
    )
    assert result.viewpoint is Viewpoint.UNKNOWN
    assert result.camera_roll_degrees is None
    assert result.subject_distance is None
    assert not result.resolution_sufficient
    assert not result.acceptable

    try:
        analyze_camera_quality(np.zeros((10, 10), dtype=np.uint8), full_pose())
    except ValueError as error:
        assert "RGB" in str(error)
    else:
        raise AssertionError("invalid image should fail")
