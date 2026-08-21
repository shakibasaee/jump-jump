"""Interpretable, confidence-aware reference trajectory comparison."""

from __future__ import annotations

from dataclasses import dataclass
from math import hypot
from typing import Literal

from fitness_coach.reference_motion import PhaseMarker, ReferenceFrame, ReferenceMotion


@dataclass(frozen=True, slots=True)
class Deviation:
    metric: str
    phase_id: str
    severity: Literal["info", "warning"]
    confidence: float
    evidence: str
    user_timestamp_ms: int
    reference_timestamp_ms: int


@dataclass(frozen=True, slots=True)
class ComparisonResult:
    aligned_pairs: tuple[tuple[int, int], ...]
    deviations: tuple[Deviation, ...]
    abstention_reason: str | None = None


def _normalize(frame: ReferenceFrame) -> dict[str, tuple[float, float]]:
    points = frame.landmarks
    pelvis = points.get("left_hip") or points.get("right_hip")
    shoulder = points.get("left_shoulder") or points.get("right_shoulder")
    if pelvis is None or shoulder is None:
        return {}
    scale = hypot(shoulder.x - pelvis.x, shoulder.y - pelvis.y)
    if scale < 1e-6:
        return {}
    return {
        name: ((point.x - pelvis.x) / scale, (point.y - pelvis.y) / scale)
        for name, point in points.items()
        if point.confidence >= 0.5 and not point.imputed
    }


def _distance(user: ReferenceFrame, reference: ReferenceFrame) -> float | None:
    a, b = _normalize(user), _normalize(reference)
    common = set(a) & set(b)
    if not common:
        return None
    return sum(
        hypot(a[name][0] - b[name][0], a[name][1] - b[name][1]) for name in common
    ) / len(common)


def _phase_at(markers: tuple[PhaseMarker, ...], timestamp_ms: int) -> str | None:
    for index, marker in enumerate(markers):
        is_final_endpoint = index == len(markers) - 1 and timestamp_ms == marker.end_ms
        if marker.start_ms <= timestamp_ms < marker.end_ms or is_final_endpoint:
            return marker.phase_id
    return None


def _frame_phases(
    frames: tuple[ReferenceFrame, ...], markers: tuple[PhaseMarker, ...]
) -> tuple[str, ...] | None:
    phases = tuple(_phase_at(markers, frame.timestamp_ms) for frame in frames)
    if any(phase is None for phase in phases):
        return None
    return tuple(phase for phase in phases if phase is not None)


def _phase_sequence(phases: tuple[str, ...]) -> tuple[str, ...]:
    sequence: list[str] = []
    for phase in phases:
        if not sequence or phase != sequence[-1]:
            sequence.append(phase)
    return tuple(sequence)


def constrained_dtw(
    user: tuple[ReferenceFrame, ...],
    reference: tuple[ReferenceFrame, ...],
    *,
    user_phases: tuple[PhaseMarker, ...],
    reference_phases: tuple[PhaseMarker, ...],
) -> tuple[tuple[int, int], ...]:
    """Align only matching phases with monotonic DTW and no raw-pixel inputs."""

    if not user or not reference:
        return ()
    user_frame_phases = _frame_phases(user, user_phases)
    reference_frame_phases = _frame_phases(reference, reference_phases)
    if user_frame_phases is None or reference_frame_phases is None:
        return ()
    if _phase_sequence(user_frame_phases) != _phase_sequence(reference_frame_phases):
        return ()

    costs: dict[tuple[int, int], tuple[float, tuple[tuple[int, int], ...]]] = {}
    for i, item in enumerate(user):
        for j, target in enumerate(reference):
            if user_frame_phases[i] != reference_frame_phases[j]:
                continue
            distance = _distance(item, target)
            if distance is None:
                continue
            choices = [
                costs[key]
                for key in ((i - 1, j), (i, j - 1), (i - 1, j - 1))
                if key in costs
            ]
            if i == j == 0:
                costs[i, j] = (distance, ((i, j),))
            elif choices:
                previous = min(choices, key=lambda entry: entry[0])
                costs[i, j] = (previous[0] + distance, (*previous[1], (i, j)))
    return costs.get((len(user) - 1, len(reference) - 1), (0.0, ()))[1]


def compare_repetition(
    user: tuple[ReferenceFrame, ...],
    reference: ReferenceMotion,
    *,
    user_phases: tuple[PhaseMarker, ...],
) -> ComparisonResult:
    if reference.review_status != "reviewed" or not reference.licensing_review_id:
        return ComparisonResult((), (), "reference_not_reviewed")
    pairs = constrained_dtw(
        user,
        reference.frames,
        user_phases=user_phases,
        reference_phases=reference.phases,
    )
    if not pairs:
        return ComparisonResult((), (), "incompatible_or_low_confidence")
    deviations: list[Deviation] = []
    for user_index, reference_index in pairs:
        distance = _distance(user[user_index], reference.frames[reference_index])
        if distance is None or distance <= 0.2:
            continue
        phase = next(
            (
                item.phase_id
                for item in reference.phases
                if item.start_ms
                <= reference.frames[reference_index].timestamp_ms
                < item.end_ms
            ),
            "unknown",
        )
        deviations.append(
            Deviation(
                "normalized_pose_distance",
                phase,
                "warning" if distance > 0.35 else "info",
                min(
                    user[user_index].landmarks.values(), key=lambda p: p.confidence
                ).confidence,
                f"normalized pose distance {distance:.2f}",
                user[user_index].timestamp_ms,
                reference.frames[reference_index].timestamp_ms,
            )
        )
    return ComparisonResult(pairs, tuple(deviations[:2]))
