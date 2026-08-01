"""Tests for estimator-neutral landmark contracts."""

from dataclasses import FrozenInstanceError

import pytest

from fitness_coach.domain import (
    CoordinateSpace,
    EstimatorMetadata,
    InferenceDevice,
    Landmark,
    LandmarkName,
    MissingLandmarksError,
    PoseFrame,
)


def landmark(
    name: LandmarkName,
    *,
    visibility: float = 1.0,
    presence: float = 1.0,
) -> Landmark:
    return Landmark(
        name=name,
        x=0.25,
        y=0.5,
        visibility=visibility,
        presence=presence,
    )


def test_landmark_validates_coordinates_and_confidence() -> None:
    with pytest.raises(ValueError, match="x must be finite"):
        Landmark(name=LandmarkName.NOSE, x=float("nan"), y=0.0)
    with pytest.raises(ValueError, match="visibility"):
        landmark(LandmarkName.NOSE, visibility=1.1)
    with pytest.raises(ValueError, match="minimum_confidence"):
        landmark(LandmarkName.NOSE).is_reliable(-0.1)


def test_landmark_reliability_requires_visibility_and_presence() -> None:
    assert landmark(LandmarkName.NOSE, visibility=0.8, presence=0.9).is_reliable(0.8)
    assert not landmark(LandmarkName.NOSE, visibility=0.9, presence=0.7).is_reliable(
        0.8
    )


def test_pose_frame_defensively_copies_and_freezes_landmarks() -> None:
    source = {LandmarkName.LEFT_HIP: landmark(LandmarkName.LEFT_HIP)}
    frame = PoseFrame(timestamp_ms=10, landmarks=source)
    source.clear()

    assert LandmarkName.LEFT_HIP in frame.landmarks
    with pytest.raises(TypeError):
        frame.landmarks[LandmarkName.RIGHT_HIP] = landmark(  # type: ignore[index]
            LandmarkName.RIGHT_HIP
        )
    with pytest.raises(FrozenInstanceError):
        frame.timestamp_ms = 11  # type: ignore[misc]


def test_pose_frame_rejects_invalid_identity_and_mapping() -> None:
    with pytest.raises(ValueError, match="timestamp_ms"):
        PoseFrame(timestamp_ms=-1, landmarks={})
    with pytest.raises(ValueError, match="track_id"):
        PoseFrame(timestamp_ms=0, landmarks={}, track_id=" ")
    with pytest.raises(ValueError, match="mapping key"):
        PoseFrame(
            timestamp_ms=0,
            landmarks={LandmarkName.LEFT_HIP: landmark(LandmarkName.RIGHT_HIP)},
        )


def test_pose_frame_carries_validated_estimator_metadata() -> None:
    metadata = EstimatorMetadata(
        model_name="pose",
        model_version="1",
        model_checksum="abc",
        coordinate_space=CoordinateSpace.NORMALIZED_IMAGE,
        image_width=1280,
        image_height=720,
        mirrored=True,
        inference_device=InferenceDevice.WEBGL,
    )
    frame = PoseFrame(timestamp_ms=0, landmarks={}, estimator=metadata)
    assert frame.estimator is metadata
    with pytest.raises(ValueError, match="dimensions"):
        EstimatorMetadata(
            model_name="pose",
            model_version="1",
            coordinate_space=CoordinateSpace.NORMALIZED_IMAGE,
            image_width=0,
            image_height=720,
            mirrored=False,
        )
    with pytest.raises(ValueError, match="coordinate space"):
        PoseFrame(
            timestamp_ms=0,
            landmarks={},
            coordinate_space=CoordinateSpace.WORLD,
            estimator=metadata,
        )


def test_pose_frame_requires_landmarks_in_request_order() -> None:
    left = landmark(LandmarkName.LEFT_HIP)
    right = landmark(LandmarkName.RIGHT_HIP)
    frame = PoseFrame(
        timestamp_ms=0,
        landmarks={left.name: left, right.name: right},
    )

    assert frame.require((LandmarkName.RIGHT_HIP, LandmarkName.LEFT_HIP)) == (
        right,
        left,
    )
    with pytest.raises(MissingLandmarksError) as error:
        frame.require((LandmarkName.LEFT_HIP, LandmarkName.LEFT_KNEE))
    assert error.value.missing == {LandmarkName.LEFT_KNEE}


def test_pose_frame_filters_reliable_landmarks() -> None:
    strong = landmark(LandmarkName.LEFT_HIP, visibility=0.9, presence=0.8)
    weak = landmark(LandmarkName.RIGHT_HIP, visibility=0.9, presence=0.5)
    frame = PoseFrame(
        timestamp_ms=0,
        landmarks={strong.name: strong, weak.name: weak},
    )

    assert tuple(frame.reliable_landmarks(0.8)) == (LandmarkName.LEFT_HIP,)
