"""Deterministic kinematic features from canonical pose traces."""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import numpy.typing as npt

from fitness_coach.domain import LandmarkName
from fitness_coach.evaluation.pose_schema import PoseTrace, TraceFrame, TracePose

JOINTS = (
    LandmarkName.NOSE,
    LandmarkName.LEFT_SHOULDER,
    LandmarkName.RIGHT_SHOULDER,
    LandmarkName.LEFT_ELBOW,
    LandmarkName.RIGHT_ELBOW,
    LandmarkName.LEFT_WRIST,
    LandmarkName.RIGHT_WRIST,
    LandmarkName.LEFT_HIP,
    LandmarkName.RIGHT_HIP,
    LandmarkName.LEFT_KNEE,
    LandmarkName.RIGHT_KNEE,
    LandmarkName.LEFT_ANKLE,
    LandmarkName.RIGHT_ANKLE,
)
JOINT_INDEX = {name: index for index, name in enumerate(JOINTS)}
BONES = (
    (LandmarkName.LEFT_SHOULDER, LandmarkName.RIGHT_SHOULDER),
    (LandmarkName.LEFT_SHOULDER, LandmarkName.LEFT_ELBOW),
    (LandmarkName.LEFT_ELBOW, LandmarkName.LEFT_WRIST),
    (LandmarkName.RIGHT_SHOULDER, LandmarkName.RIGHT_ELBOW),
    (LandmarkName.RIGHT_ELBOW, LandmarkName.RIGHT_WRIST),
    (LandmarkName.LEFT_SHOULDER, LandmarkName.LEFT_HIP),
    (LandmarkName.RIGHT_SHOULDER, LandmarkName.RIGHT_HIP),
    (LandmarkName.LEFT_HIP, LandmarkName.RIGHT_HIP),
    (LandmarkName.LEFT_HIP, LandmarkName.LEFT_KNEE),
    (LandmarkName.LEFT_KNEE, LandmarkName.LEFT_ANKLE),
    (LandmarkName.RIGHT_HIP, LandmarkName.RIGHT_KNEE),
    (LandmarkName.RIGHT_KNEE, LandmarkName.RIGHT_ANKLE),
)
ANGLE_SPECS = (
    (
        "left_elbow",
        LandmarkName.LEFT_SHOULDER,
        LandmarkName.LEFT_ELBOW,
        LandmarkName.LEFT_WRIST,
    ),
    (
        "right_elbow",
        LandmarkName.RIGHT_SHOULDER,
        LandmarkName.RIGHT_ELBOW,
        LandmarkName.RIGHT_WRIST,
    ),
    (
        "left_hip",
        LandmarkName.LEFT_SHOULDER,
        LandmarkName.LEFT_HIP,
        LandmarkName.LEFT_KNEE,
    ),
    (
        "right_hip",
        LandmarkName.RIGHT_SHOULDER,
        LandmarkName.RIGHT_HIP,
        LandmarkName.RIGHT_KNEE,
    ),
    (
        "left_knee",
        LandmarkName.LEFT_HIP,
        LandmarkName.LEFT_KNEE,
        LandmarkName.LEFT_ANKLE,
    ),
    (
        "right_knee",
        LandmarkName.RIGHT_HIP,
        LandmarkName.RIGHT_KNEE,
        LandmarkName.RIGHT_ANKLE,
    ),
)

FloatArray = npt.NDArray[np.float32]
BoolArray = npt.NDArray[np.bool_]


@dataclass(frozen=True, slots=True)
class SequenceFeatures:
    timestamps_ms: npt.NDArray[np.int64]
    coordinates: FloatArray
    coordinate_mask: BoolArray
    confidence: FloatArray
    bone_vectors: FloatArray
    bone_mask: BoolArray
    angles_degrees: FloatArray
    angle_mask: BoolArray
    velocities_per_second: FloatArray
    velocity_mask: BoolArray
    accelerations_per_second2: FloatArray
    acceleration_mask: BoolArray

    @property
    def frames(self) -> int:
        return int(self.timestamps_ms.shape[0])

    def matrix(self) -> FloatArray:
        """Return `[frames, features]` with values and explicit masks."""

        blocks = (
            self.coordinates.reshape(self.frames, -1),
            self.bone_vectors.reshape(self.frames, -1),
            self.angles_degrees / 180.0,
            self.velocities_per_second.reshape(self.frames, -1),
            self.accelerations_per_second2.reshape(self.frames, -1),
            self.confidence,
            self.coordinate_mask.astype(np.float32),
            self.bone_mask.astype(np.float32),
            self.angle_mask.astype(np.float32),
            self.velocity_mask.astype(np.float32),
            self.acceleration_mask.astype(np.float32),
        )
        return np.concatenate(blocks, axis=1, dtype=np.float32)

    def feature_names(self) -> tuple[str, ...]:
        names: list[str] = []
        for prefix in ("coordinate",):
            names.extend(
                f"{prefix}.{joint.value}.{axis}"
                for joint in JOINTS
                for axis in ("x", "y", "z")
            )
        names.extend(
            f"bone.{first.value}_to_{last.value}.{axis}"
            for first, last in BONES
            for axis in ("x", "y", "z")
        )
        names.extend(f"angle.{name}.normalized" for name, *_ in ANGLE_SPECS)
        for prefix in ("velocity", "acceleration"):
            names.extend(
                f"{prefix}.{joint.value}.{axis}"
                for joint in JOINTS
                for axis in ("x", "y", "z")
            )
        names.extend(f"confidence.{joint.value}" for joint in JOINTS)
        names.extend(f"mask.coordinate.{joint.value}" for joint in JOINTS)
        names.extend(
            f"mask.bone.{first.value}_to_{last.value}" for first, last in BONES
        )
        names.extend(f"mask.angle.{name}" for name, *_ in ANGLE_SPECS)
        names.extend(f"mask.velocity.{joint.value}" for joint in JOINTS)
        names.extend(f"mask.acceleration.{joint.value}" for joint in JOINTS)
        return tuple(names)


def extract_sequence_features(
    trace: PoseTrace, *, confidence_threshold: float = 0.5
) -> SequenceFeatures:
    """Create centered, torso-normalized kinematic features for every frame."""

    if not 0 <= confidence_threshold <= 1:
        raise ValueError("confidence_threshold must be between 0 and 1")
    frames = len(trace.frames)
    coordinates = np.zeros((frames, len(JOINTS), 3), dtype=np.float32)
    coordinate_mask = np.zeros((frames, len(JOINTS)), dtype=np.bool_)
    confidence = np.zeros((frames, len(JOINTS)), dtype=np.float32)
    bone_vectors = np.zeros((frames, len(BONES), 3), dtype=np.float32)
    bone_mask = np.zeros((frames, len(BONES)), dtype=np.bool_)
    angles = np.zeros((frames, len(ANGLE_SPECS)), dtype=np.float32)
    angle_mask = np.zeros((frames, len(ANGLE_SPECS)), dtype=np.bool_)

    for frame_index, frame in enumerate(trace.frames):
        pose = _select_pose(frame)
        if pose is None:
            continue
        for joint_index, name in enumerate(JOINTS):
            landmark = pose.landmarks.get(name)
            if landmark is not None:
                confidence[frame_index, joint_index] = landmark.confidence
        origin_scale = _origin_and_scale(pose, confidence_threshold)
        if origin_scale is None:
            continue
        origin, scale = origin_scale
        for joint_index, name in enumerate(JOINTS):
            landmark = pose.landmarks.get(name)
            if landmark is None:
                continue
            if landmark.confidence < confidence_threshold:
                continue
            coordinates[frame_index, joint_index] = (
                (landmark.x - origin[0]) / scale,
                (landmark.y - origin[1]) / scale,
                landmark.z / scale,
            )
            coordinate_mask[frame_index, joint_index] = True
        for bone_index, (first, last) in enumerate(BONES):
            first_index, last_index = JOINT_INDEX[first], JOINT_INDEX[last]
            if (
                coordinate_mask[frame_index, first_index]
                and coordinate_mask[frame_index, last_index]
            ):
                bone_vectors[frame_index, bone_index] = (
                    coordinates[frame_index, last_index]
                    - coordinates[frame_index, first_index]
                )
                bone_mask[frame_index, bone_index] = True
        for angle_index, (_, first, vertex, last) in enumerate(ANGLE_SPECS):
            indexes = (JOINT_INDEX[first], JOINT_INDEX[vertex], JOINT_INDEX[last])
            if all(coordinate_mask[frame_index, index] for index in indexes):
                angle = _angle_degrees(
                    coordinates[frame_index, indexes[0]],
                    coordinates[frame_index, indexes[1]],
                    coordinates[frame_index, indexes[2]],
                )
                if angle is not None:
                    angles[frame_index, angle_index] = angle
                    angle_mask[frame_index, angle_index] = True

    timestamps = np.asarray(
        [frame.timestamp_ms for frame in trace.frames], dtype=np.int64
    )
    velocities, velocity_mask = _differentiate(coordinates, coordinate_mask, timestamps)
    accelerations, acceleration_mask = _differentiate(
        velocities, velocity_mask, timestamps
    )
    return SequenceFeatures(
        timestamps_ms=timestamps,
        coordinates=coordinates,
        coordinate_mask=coordinate_mask,
        confidence=confidence,
        bone_vectors=bone_vectors,
        bone_mask=bone_mask,
        angles_degrees=angles,
        angle_mask=angle_mask,
        velocities_per_second=velocities,
        velocity_mask=velocity_mask,
        accelerations_per_second2=accelerations,
        acceleration_mask=acceleration_mask,
    )


def _differentiate(
    values: FloatArray,
    valid: BoolArray,
    timestamps_ms: npt.NDArray[np.int64],
) -> tuple[FloatArray, BoolArray]:
    derivative = np.zeros_like(values, dtype=np.float32)
    derivative_mask = np.zeros_like(valid, dtype=np.bool_)
    for index in range(1, values.shape[0]):
        elapsed_seconds = (timestamps_ms[index] - timestamps_ms[index - 1]) / 1000
        if elapsed_seconds <= 0:
            continue
        available = valid[index] & valid[index - 1]
        derivative[index, available] = (
            values[index, available] - values[index - 1, available]
        ) / elapsed_seconds
        derivative_mask[index, available] = True
    return derivative, derivative_mask


def _origin_and_scale(
    pose: TracePose, confidence_threshold: float
) -> tuple[tuple[float, float], float] | None:
    names = (
        LandmarkName.LEFT_SHOULDER,
        LandmarkName.RIGHT_SHOULDER,
        LandmarkName.LEFT_HIP,
        LandmarkName.RIGHT_HIP,
    )
    points = [pose.landmarks.get(name) for name in names]
    if any(
        point is None or point.confidence < confidence_threshold for point in points
    ):
        return None
    left_shoulder, right_shoulder, left_hip, right_hip = points
    assert left_shoulder is not None
    assert right_shoulder is not None
    assert left_hip is not None
    assert right_hip is not None
    shoulder_midpoint = (
        (left_shoulder.x + right_shoulder.x) / 2,
        (left_shoulder.y + right_shoulder.y) / 2,
    )
    hip_midpoint = (
        (left_hip.x + right_hip.x) / 2,
        (left_hip.y + right_hip.y) / 2,
    )
    scale = float(np.linalg.norm(np.subtract(shoulder_midpoint, hip_midpoint)))
    return (hip_midpoint, scale) if scale > 1e-9 else None


def _select_pose(frame: TraceFrame) -> TracePose | None:
    if not frame.poses:
        return None
    return next(
        (pose for pose in frame.poses if pose.track_id == "primary"), frame.poses[0]
    )


def _angle_degrees(
    first: FloatArray, vertex: FloatArray, last: FloatArray
) -> float | None:
    first_vector = first - vertex
    last_vector = last - vertex
    denominator = float(np.linalg.norm(first_vector) * np.linalg.norm(last_vector))
    if denominator <= 1e-9:
        return None
    cosine = float(np.dot(first_vector, last_vector) / denominator)
    return float(np.degrees(np.arccos(np.clip(cosine, -1.0, 1.0))))
