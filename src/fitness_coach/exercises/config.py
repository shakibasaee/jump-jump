"""Strict, versioned exercise-definition configuration models."""

import re
from enum import StrEnum
from typing import Literal, Self

from pydantic import BaseModel, ConfigDict, Field, model_validator

from fitness_coach.domain import ExerciseDefinition, LandmarkName

IDENTIFIER_PATTERN = re.compile(r"^[a-z][a-z0-9_]*$")


class FrozenConfigModel(BaseModel):
    """Base behavior shared by immutable strict configuration models."""

    model_config = ConfigDict(frozen=True, extra="forbid")


class ConditionOperator(StrEnum):
    """Declarative comparison supported by future phase and rule engines."""

    GREATER_THAN = "gt"
    GREATER_THAN_OR_EQUAL = "gte"
    LESS_THAN = "lt"
    LESS_THAN_OR_EQUAL = "lte"


class ConditionSpec(FrozenConfigModel):
    """One named metric comparison without executable configuration code."""

    metric: str = Field(min_length=1, pattern=IDENTIFIER_PATTERN.pattern)
    operator: ConditionOperator
    threshold: float


class PhaseSpec(FrozenConfigModel):
    """One phase available to an exercise state machine."""

    phase_id: str = Field(min_length=1, pattern=IDENTIFIER_PATTERN.pattern)


class TransitionSpec(FrozenConfigModel):
    """Declarative transition between two configured exercise phases."""

    from_phase: str = Field(min_length=1, pattern=IDENTIFIER_PATTERN.pattern)
    to_phase: str = Field(min_length=1, pattern=IDENTIFIER_PATTERN.pattern)
    conditions: tuple[ConditionSpec, ...] = Field(min_length=1)
    minimum_duration_ms: int = Field(default=0, ge=0)


class MetricSpec(FrozenConfigModel):
    """Named reusable calculator requested by an exercise definition."""

    name: str = Field(min_length=1, pattern=IDENTIFIER_PATTERN.pattern)
    calculator: str = Field(min_length=1, pattern=IDENTIFIER_PATTERN.pattern)
    parameters: dict[str, str | int | float | bool] = Field(default_factory=dict)


class ExerciseSpec(FrozenConfigModel):
    """Complete validated exercise plugin configuration."""

    schema_version: Literal[1] = 1
    exercise_id: str = Field(min_length=1, pattern=IDENTIFIER_PATTERN.pattern)
    display_name: str = Field(min_length=1)
    version: int = Field(ge=1)
    required_landmarks: tuple[LandmarkName, ...] = Field(min_length=1)
    initial_phase: str = Field(min_length=1, pattern=IDENTIFIER_PATTERN.pattern)
    phases: tuple[PhaseSpec, ...] = Field(min_length=1)
    transitions: tuple[TransitionSpec, ...] = ()
    metrics: tuple[MetricSpec, ...] = ()
    tags: tuple[str, ...] = ()
    parameters: dict[str, str | int | float | bool] = Field(default_factory=dict)

    @model_validator(mode="after")
    def validate_graph(self) -> Self:
        """Validate uniqueness and all references in the phase graph."""

        phase_ids = tuple(phase.phase_id for phase in self.phases)
        if len(phase_ids) != len(set(phase_ids)):
            raise ValueError("phase identifiers must be unique")
        if self.initial_phase not in phase_ids:
            raise ValueError("initial_phase must reference a configured phase")
        for transition in self.transitions:
            if transition.from_phase not in phase_ids:
                raise ValueError(
                    "transition from_phase must reference a configured phase"
                )
            if transition.to_phase not in phase_ids:
                raise ValueError(
                    "transition to_phase must reference a configured phase"
                )
        if len(self.required_landmarks) != len(set(self.required_landmarks)):
            raise ValueError("required_landmarks must be unique")
        metric_names = tuple(metric.name for metric in self.metrics)
        if len(metric_names) != len(set(metric_names)):
            raise ValueError("metric names must be unique")
        if len(self.tags) != len(set(self.tags)):
            raise ValueError("tags must be unique")
        return self

    def to_domain(self) -> ExerciseDefinition:
        """Convert configuration metadata into the stable domain contract."""

        return ExerciseDefinition(
            exercise_id=self.exercise_id,
            display_name=self.display_name,
            version=self.version,
            required_landmarks=frozenset(self.required_landmarks),
            phase_ids=tuple(phase.phase_id for phase in self.phases),
        )
