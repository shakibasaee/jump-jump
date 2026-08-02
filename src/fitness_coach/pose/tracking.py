"""Stable multi-person identity assignment over detector pose batches."""

from __future__ import annotations

import math
from dataclasses import dataclass, replace

from fitness_coach.domain import PoseFrame


@dataclass(slots=True)
class _Track:
    x: float
    y: float
    missed_frames: int = 0


class StableMultiPersonTracker:
    """Assign stable IDs using gated centroid matching and short occlusion memory."""

    def __init__(self, *, maximum_distance: float = 0.2, maximum_missing: int = 5):
        if maximum_distance <= 0 or maximum_missing < 0:
            raise ValueError("tracking thresholds are invalid")
        self._maximum_distance = maximum_distance
        self._maximum_missing = maximum_missing
        self._tracks: dict[str, _Track] = {}
        self._next_id = 1

    def update(self, detections: tuple[PoseFrame, ...]) -> tuple[PoseFrame, ...]:
        centroids = [_centroid(item) for item in detections]
        candidates = sorted(
            (
                (math.dist((track.x, track.y), centroid), track_id, index)
                for track_id, track in self._tracks.items()
                for index, centroid in enumerate(centroids)
            ),
            key=lambda item: item[0],
        )
        assigned_tracks: set[str] = set()
        assigned_detections: set[int] = set()
        identities: dict[int, str] = {}
        for distance, track_id, index in candidates:
            if distance > self._maximum_distance:
                break
            if track_id in assigned_tracks or index in assigned_detections:
                continue
            assigned_tracks.add(track_id)
            assigned_detections.add(index)
            identities[index] = track_id
        for track_id, track in tuple(self._tracks.items()):
            if track_id not in assigned_tracks:
                track.missed_frames += 1
                if track.missed_frames > self._maximum_missing:
                    del self._tracks[track_id]
        for index, centroid in enumerate(centroids):
            identity = identities.get(index)
            if identity is None:
                identity = f"person-{self._next_id:04d}"
                self._next_id += 1
                identities[index] = identity
            self._tracks[identity] = _Track(x=centroid[0], y=centroid[1])
        return tuple(
            replace(detection, track_id=identities[index])
            for index, detection in enumerate(detections)
        )

    def reset(self) -> None:
        self._tracks.clear()
        self._next_id = 1


def _centroid(frame: PoseFrame) -> tuple[float, float]:
    reliable = tuple(
        item
        for item in frame.landmarks.values()
        if min(item.visibility, item.presence) >= 0.5
    )
    if not reliable:
        raise ValueError("cannot track a detection without reliable landmarks")
    return (
        sum(item.x for item in reliable) / len(reliable),
        sum(item.y for item in reliable) / len(reliable),
    )
