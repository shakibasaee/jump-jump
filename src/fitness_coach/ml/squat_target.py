"""Canonical semantics for the squat-only P0.3 calibration target.

This module is the semantic source for the current annotation and evaluation
contract.  Its identifiers and operational definitions are frozen as the input
to annotation-guide work and rater calibration.  The numeric thresholds remain
calibration candidates: they are not approved for collection, are not clinical
claims, and must not be changed without a recorded protocol-version decision.
"""

from __future__ import annotations

from dataclasses import dataclass

SQUAT_EXERCISE_ID = "squat"
SQUAT_PROTOCOL_VERSION = "1.0.0"
SQUAT_ANNOTATION_SCHEMA_VERSION = 2
SQUAT_PHASE_LABELS = ("standing", "eccentric", "bottom", "concentric")
SQUAT_FORM_ERROR_LABELS = (
    "insufficient_depth",
    "excessive_torso_lean",
    "left_right_knee_timing_difference",
)
TRIAL_VALIDITY_LABELS = ("invalid", "valid")


@dataclass(frozen=True, slots=True)
class ObservableLabelDefinition:
    """Human-labeling rule; thresholds are protocol values, not clinical claims."""

    label: str
    definition: str
    required_views: tuple[str, ...]
    required_landmarks: tuple[str, ...]
    uncertainty_rule: str
    abstention_rule: str


@dataclass(frozen=True, slots=True)
class TaskDefinition:
    """Independent learning-target contract used by annotation and evaluation."""

    task: str
    output_unit: str
    label_definition: str
    uncertainty_option: str
    abstention_policy: str


SQUAT_TASK_DEFINITIONS = (
    TaskDefinition(
        task="trial_validity",
        output_unit="trial",
        label_definition=(
            "valid: exactly one visible participant attempts at least one complete "
            "bodyweight squat under a supported camera protocol; invalid: a protocol "
            "violation is positively observable."
        ),
        uncertainty_option=(
            "uncertain when available evidence cannot distinguish valid from invalid; "
            "uncertain is never mapped to invalid."
        ),
        abstention_policy=(
            "Abstain when framing, occlusion, identity, exercise, or camera "
            "evidence is insufficient. Invalid and abstained examples receive no "
            "movement labels."
        ),
    ),
    TaskDefinition(
        task="phase_classification",
        output_unit="decoded frame",
        label_definition=(
            "standing: stable upright posture; eccentric: sustained downward hip/knee "
            "flexion; bottom: transition interval around maximum depth; concentric: "
            "sustained upward extension back toward standing."
        ),
        uncertainty_option=(
            "Leave ambiguous transition frames unlabeled; mark the whole task "
            "uncertain when a defensible phase sequence cannot be produced."
        ),
        abstention_policy=(
            "Exclude unlabeled frames from loss. Abstain for occlusion, discontinuous "
            "tracking, non-squat motion, or an ambiguous direction reversal."
        ),
    ),
    TaskDefinition(
        task="rep_boundary_detection",
        output_unit="start/end timestamp event",
        label_definition=(
            "start: first frame of sustained eccentric movement after stable standing; "
            "end: first frame of stable standing after concentric movement."
        ),
        uncertainty_option=(
            "Mark the task uncertain when either event cannot be localized to a "
            "two-frame tolerance after frame-by-frame review."
        ),
        abstention_policy=(
            "Do not create an approximate positive event for a clipped, interrupted, "
            "or ambiguous attempt; mask the boundary task for that trial."
        ),
    ),
    TaskDefinition(
        task="form_error",
        output_unit="rep x error label",
        label_definition=(
            "Assess insufficient_depth, excessive_torso_lean, and "
            "left_right_knee_timing_difference independently as present or absent."
        ),
        uncertainty_option=(
            "Each error has its own uncertain and unobservable states; missing never "
            "means absent, and no general good-form label exists."
        ),
        abstention_policy=(
            "Mask only the unsupported error label when other labels remain "
            "observable; require a controlled reason for every "
            "uncertain/unobservable assessment."
        ),
    ),
)


SQUAT_FORM_ERROR_DEFINITIONS = (
    ObservableLabelDefinition(
        label="insufficient_depth",
        definition=(
            "At the deepest confidently visible frame, the hip-joint centre remains "
            "more than 0.05 torso lengths vertically above the knee-joint centre."
        ),
        required_views=("side_left", "side_right", "front_oblique", "rear_oblique"),
        required_landmarks=(
            "left_hip",
            "right_hip",
            "left_knee",
            "right_knee",
            "left_shoulder",
            "right_shoulder",
        ),
        uncertainty_rule=(
            "Use uncertain when the measured margin is within +/-0.05 torso lengths "
            "of the threshold or the deepest frame is ambiguous."
        ),
        abstention_rule=(
            "Use unobservable for frontal-only views, occluded hip/knee landmarks, "
            "or perspective that prevents a defensible depth comparison."
        ),
    ),
    ObservableLabelDefinition(
        label="excessive_torso_lean",
        definition=(
            "The shoulder-midpoint to hip-midpoint trunk axis is more than 45 degrees "
            "from vertical for at least 150 ms during eccentric or bottom phase."
        ),
        required_views=("side_left", "side_right", "front_oblique", "rear_oblique"),
        required_landmarks=(
            "left_shoulder",
            "right_shoulder",
            "left_hip",
            "right_hip",
        ),
        uncertainty_rule=(
            "Use uncertain when inclination or duration is within the annotation "
            "tolerance (5 degrees or one decoded frame) of the threshold."
        ),
        abstention_rule=(
            "Use unobservable when the trunk axis or a supported sagittal/oblique "
            "view is unavailable."
        ),
    ),
    ObservableLabelDefinition(
        label="left_right_knee_timing_difference",
        definition=(
            "The left and right knees reach the eccentric-to-bottom or "
            "bottom-to-concentric transition at least 200 ms apart."
        ),
        required_views=("front", "rear", "front_oblique", "rear_oblique"),
        required_landmarks=(
            "left_hip",
            "right_hip",
            "left_knee",
            "right_knee",
            "left_ankle",
            "right_ankle",
        ),
        uncertainty_rule=(
            "Use uncertain when the observed difference is 150-250 ms or either "
            "transition frame cannot be selected consistently."
        ),
        abstention_rule=(
            "Use unobservable for side-only views, a hidden leg, landmark identity "
            "swaps, or fewer than six usable frames around a transition."
        ),
    ),
)


def form_error_definition(label: str) -> ObservableLabelDefinition:
    """Return the controlled definition for one active squat error label."""

    for definition in SQUAT_FORM_ERROR_DEFINITIONS:
        if definition.label == label:
            return definition
    raise KeyError(f"unknown squat form-error label: {label}")
