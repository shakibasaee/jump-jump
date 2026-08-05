"""Strict content and media contracts for exercise presentation."""

from __future__ import annotations

import hashlib
import json
import re
from enum import StrEnum
from pathlib import Path
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, HttpUrl, model_validator

IDENTIFIER = re.compile(r"^[a-z][a-z0-9_]*$")
SHA256 = re.compile(r"^[0-9a-f]{64}$")


class ContentModel(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid", str_strip_whitespace=True)


class Viewpoint(StrEnum):
    FRONT = "front"
    SIDE = "side"
    THREE_QUARTER = "three_quarter"


class CameraProtocol(ContentModel):
    protocol_version: int = Field(ge=1)
    supported_views: tuple[Viewpoint, ...] = Field(min_length=1)
    preferred_view: Viewpoint
    camera_height_instruction: str = Field(min_length=1, max_length=280)
    distance_instruction: str = Field(min_length=1, max_length=280)
    framing_instruction: str = Field(min_length=1, max_length=280)
    floor_visible: bool = True
    full_body_required: bool = True

    @model_validator(mode="after")
    def validate_preferred_view(self) -> CameraProtocol:
        if self.preferred_view not in self.supported_views:
            raise ValueError("preferred_view must be one of supported_views")
        if len(self.supported_views) != len(set(self.supported_views)):
            raise ValueError("supported_views must be unique")
        return self


class DemonstrationAsset(ContentModel):
    asset_id: str = Field(min_length=1, pattern=IDENTIFIER.pattern)
    media_url: str = Field(pattern=r"^/assets/media/[a-z0-9_./-]+$")
    poster_url: str = Field(pattern=r"^/assets/media/[a-z0-9_./-]+$")
    media_type: Literal["video/webm", "video/mp4"]
    duration_ms: int = Field(gt=0, le=120_000)
    checksum_sha256: str = Field(pattern=SHA256.pattern)
    license_name: str = Field(min_length=1, max_length=120)
    license_url: HttpUrl | None = None
    ownership: Literal["owned", "licensed"]
    viewpoint: Viewpoint
    protocol_version: int = Field(ge=1)
    accessibility_label: str = Field(min_length=1, max_length=180)
    transcript: str = Field(min_length=1, max_length=1000)
    reference_motion_id: str | None = Field(default=None, pattern=IDENTIFIER.pattern)


class ExerciseContent(ContentModel):
    schema_version: Literal[1] = 1
    exercise_id: str = Field(min_length=1, pattern=IDENTIFIER.pattern)
    title: str = Field(min_length=1, max_length=80)
    short_description: str = Field(min_length=1, max_length=180)
    category: str = Field(min_length=1, max_length=60)
    display_order: int = Field(ge=1)
    energy_met: float = Field(gt=0, le=30)
    setup_summary: str = Field(min_length=1, max_length=280)
    cues: tuple[str, ...] = Field(min_length=1, max_length=6)
    camera: CameraProtocol
    demonstrations: tuple[DemonstrationAsset, ...] = Field(min_length=1)

    @model_validator(mode="after")
    def validate_assets(self) -> ExerciseContent:
        if len(self.cues) != len(set(self.cues)):
            raise ValueError("cues must be unique")
        asset_ids = tuple(item.asset_id for item in self.demonstrations)
        if len(asset_ids) != len(set(asset_ids)):
            raise ValueError("demonstration asset IDs must be unique")
        if any(
            item.protocol_version != self.camera.protocol_version
            for item in self.demonstrations
        ):
            raise ValueError("demonstration protocol version must match camera")
        return self


class ExerciseContentRegistry:
    def __init__(self, content: tuple[ExerciseContent, ...]) -> None:
        identifiers = tuple(item.exercise_id for item in content)
        if len(identifiers) != len(set(identifiers)):
            raise ValueError("exercise content IDs must be unique")
        orders = tuple(item.display_order for item in content)
        if len(orders) != len(set(orders)):
            raise ValueError("exercise content display_order values must be unique")
        self._content = {item.exercise_id: item for item in content}

    def get(self, exercise_id: str) -> ExerciseContent:
        try:
            return self._content[exercise_id]
        except KeyError as error:
            raise LookupError(f"exercise content not found: {exercise_id}") from error

    def all(self) -> tuple[ExerciseContent, ...]:
        return tuple(
            sorted(self._content.values(), key=lambda item: item.display_order)
        )


def load_content_directory(
    directory: Path, *, media_root: Path | None = None
) -> tuple[ExerciseContent, ...]:
    """Load reviewed JSON metadata and verify each owned/local media checksum."""

    if not directory.is_dir():
        raise FileNotFoundError(
            f"exercise content directory does not exist: {directory}"
        )
    root = media_root or directory.parent.parent / "web"
    content: list[ExerciseContent] = []
    for path in sorted(directory.glob("*.json")):
        payload = json.loads(path.read_text(encoding="utf-8"))
        item = ExerciseContent.model_validate(payload)
        for asset in item.demonstrations:
            relative = asset.media_url.removeprefix("/assets/")
            candidate = root / relative
            if not candidate.is_file():
                raise FileNotFoundError(
                    f"demonstration media does not exist: {candidate}"
                )
            checksum = hashlib.sha256(candidate.read_bytes()).hexdigest()
            if checksum != asset.checksum_sha256:
                raise ValueError(
                    f"demonstration checksum does not match: {asset.asset_id}"
                )
        content.append(item)
    if not content:
        raise ValueError(
            "exercise content directory must contain at least one JSON file"
        )
    return tuple(content)
