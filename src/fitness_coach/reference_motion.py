"""Immutable, reviewed reference-motion artifacts and offline builder."""

from __future__ import annotations

import argparse
import hashlib
import hmac
import json
from collections.abc import Sequence
from itertools import pairwise
from pathlib import Path
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator


class _Model(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")


class ReferencePoint(_Model):
    x: float = Field(ge=-2, le=2)
    y: float = Field(ge=-2, le=2)
    z: float = Field(ge=-2, le=2)
    confidence: float = Field(ge=0, le=1)
    imputed: bool = False


class ReferenceFrame(_Model):
    timestamp_ms: int = Field(ge=0)
    landmarks: dict[str, ReferencePoint] = Field(min_length=1)
    joint_angles: dict[str, float] = Field(default_factory=dict)
    velocities: dict[str, float] = Field(default_factory=dict)


class PhaseMarker(_Model):
    phase_id: str = Field(min_length=1)
    start_ms: int = Field(ge=0)
    end_ms: int = Field(gt=0)

    @model_validator(mode="after")
    def chronological(self) -> PhaseMarker:
        if self.end_ms <= self.start_ms:
            raise ValueError("phase marker end must follow start")
        return self


class MetricRange(_Model):
    name: str = Field(min_length=1)
    lower: float
    upper: float
    weight: float = Field(gt=0, le=1)

    @model_validator(mode="after")
    def ordered(self) -> MetricRange:
        if self.lower > self.upper:
            raise ValueError("metric range lower must not exceed upper")
        return self


class ReferenceMotion(_Model):
    schema_version: Literal[1] = 1
    reference_motion_id: str = Field(pattern=r"^[a-z][a-z0-9_]*$")
    exercise_id: str = Field(pattern=r"^[a-z][a-z0-9_]*$")
    protocol_version: int = Field(ge=1)
    viewpoint: Literal["front", "side", "three_quarter"]
    source_checksum_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    artifact_checksum_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    estimator: dict[str, str]
    licensing_review_id: str = Field(min_length=1)
    review_status: Literal["reviewed"]
    observable_joints: tuple[str, ...] = Field(min_length=1)
    frames: tuple[ReferenceFrame, ...] = Field(min_length=1)
    phases: tuple[PhaseMarker, ...] = Field(min_length=1)
    repetition_boundaries_ms: tuple[int, ...] = Field(min_length=1)
    acceptable_metrics: tuple[MetricRange, ...] = Field(min_length=1)

    @model_validator(mode="after")
    def validate_trace(self) -> ReferenceMotion:
        times = [frame.timestamp_ms for frame in self.frames]
        if times != sorted(set(times)):
            raise ValueError("reference frame timestamps must be unique and increasing")
        markers = list(self.phases)
        if markers != sorted(markers, key=lambda marker: marker.start_ms):
            raise ValueError("phase markers must be ordered by start time")
        if len({marker.phase_id for marker in markers}) != len(markers):
            raise ValueError("phase markers must have unique phase identifiers")
        if any(
            current.end_ms > following.start_ms
            for current, following in pairwise(markers)
        ):
            raise ValueError("phase markers must not overlap")
        if any(marker.end_ms > times[-1] for marker in self.phases):
            raise ValueError("phase marker exceeds reference trace")
        if any(_phase_at(self.phases, timestamp) is None for timestamp in times):
            raise ValueError("every reference frame must belong to a phase")
        boundaries = list(self.repetition_boundaries_ms)
        if boundaries != sorted(set(boundaries)):
            raise ValueError("repetition boundaries must be unique and increasing")
        if any(boundary > times[-1] for boundary in self.repetition_boundaries_ms):
            raise ValueError("repetition boundary exceeds reference trace")
        if len(self.observable_joints) != len(set(self.observable_joints)):
            raise ValueError("observable joints must be unique")
        return self


def _phase_at(markers: tuple[PhaseMarker, ...], timestamp_ms: int) -> str | None:
    for index, marker in enumerate(markers):
        is_final_endpoint = index == len(markers) - 1 and timestamp_ms == marker.end_ms
        if marker.start_ms <= timestamp_ms < marker.end_ms or is_final_endpoint:
            return marker.phase_id
    return None


def artifact_checksum(payload: dict[str, object]) -> str:
    copied = dict(payload)
    copied["artifact_checksum_sha256"] = "0" * 64
    return hashlib.sha256(
        json.dumps(copied, sort_keys=True, separators=(",", ":")).encode()
    ).hexdigest()


def file_checksum(path: Path) -> str:
    """Return the SHA-256 identity of one local source or artifact file."""

    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def load_reference_motion(
    artifact_path: Path, *, source_path: Path | None = None
) -> ReferenceMotion:
    """Load an artifact and fail closed on artifact or source corruption."""

    payload = json.loads(artifact_path.read_text(encoding="utf-8"))
    if not isinstance(payload, dict):
        raise ValueError("reference-motion artifact must be a JSON object")
    artifact = ReferenceMotion.model_validate(payload)
    calculated = artifact_checksum(payload)
    if not hmac.compare_digest(calculated, artifact.artifact_checksum_sha256):
        raise ValueError("reference-motion artifact checksum does not match")
    if source_path is not None:
        source_checksum = file_checksum(source_path)
        if not hmac.compare_digest(source_checksum, artifact.source_checksum_sha256):
            raise ValueError("reference-motion source checksum does not match")
    return artifact


class ReferenceMotionRegistry:
    """Immutable lookup of verified reference motions by stable identifier."""

    def __init__(self, references: tuple[ReferenceMotion, ...]) -> None:
        identifiers = tuple(item.reference_motion_id for item in references)
        if len(identifiers) != len(set(identifiers)):
            raise ValueError("reference-motion identifiers must be unique")
        self._references = {item.reference_motion_id: item for item in references}

    def get(self, reference_motion_id: str) -> ReferenceMotion:
        try:
            return self._references[reference_motion_id]
        except KeyError as error:
            raise LookupError(
                f"reference motion not found: {reference_motion_id}"
            ) from error

    def all(self) -> tuple[ReferenceMotion, ...]:
        return tuple(
            self._references[identifier] for identifier in sorted(self._references)
        )


def load_reference_motion_directory(directory: Path) -> tuple[ReferenceMotion, ...]:
    """Load and checksum-verify every reference artifact in a directory."""

    if not directory.is_dir():
        raise FileNotFoundError(
            f"reference-motion directory does not exist: {directory}"
        )
    references = tuple(
        load_reference_motion(path) for path in sorted(directory.glob("*.json"))
    )
    if not references:
        raise ValueError("reference-motion directory must contain JSON artifacts")
    ReferenceMotionRegistry(references)
    return references


def build_reference_motion(
    input_path: Path,
    output_path: Path,
    *,
    source_path: Path | None = None,
) -> ReferenceMotion:
    """Build from canonical estimator JSON; source footage remains restricted."""

    payload = json.loads(input_path.read_text(encoding="utf-8"))
    if not isinstance(payload, dict):
        raise ValueError("reference-motion input must be a JSON object")
    payload["artifact_checksum_sha256"] = "0" * 64
    draft = ReferenceMotion.model_validate(payload)
    normalized = draft.model_dump(mode="json")
    normalized["artifact_checksum_sha256"] = artifact_checksum(normalized)
    artifact = ReferenceMotion.model_validate(normalized)
    if source_path is not None and not hmac.compare_digest(
        file_checksum(source_path), artifact.source_checksum_sha256
    ):
        raise ValueError("reference-motion source checksum does not match")
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(artifact.model_dump_json(indent=2) + "\n", encoding="utf-8")
    return load_reference_motion(output_path, source_path=source_path)


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Build a reviewed reference-motion artifact"
    )
    parser.add_argument("input", type=Path, help="restricted estimator export JSON")
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument(
        "--source-media",
        type=Path,
        help="optional source media whose checksum must match the artifact",
    )
    args = parser.parse_args(argv)
    build_reference_motion(args.input, args.output, source_path=args.source_media)
    return 0
