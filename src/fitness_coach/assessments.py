"""Evidence-gated mobility and fitness assessment definitions."""

from dataclasses import dataclass
from enum import StrEnum


class ValidationStatus(StrEnum):
    EXPLORATORY = "exploratory"
    PILOT = "pilot"
    VALIDATED = "validated"


@dataclass(frozen=True, slots=True, kw_only=True)
class ValidationEvidence:
    protocol_version: str
    dataset_version: str
    subject_count: int
    subject_disjoint_test: bool
    inter_rater_agreement: float
    criterion_validity: float
    report_uri: str

    def meets_release_gate(self) -> bool:
        return (
            self.subject_count >= 100
            and self.subject_disjoint_test
            and self.inter_rater_agreement >= 0.8
            and self.criterion_validity >= 0.8
            and bool(self.report_uri.strip())
        )


@dataclass(frozen=True, slots=True, kw_only=True)
class AssessmentDefinition:
    assessment_id: str
    display_name: str
    protocol_version: str
    outputs: tuple[str, ...]
    status: ValidationStatus
    evidence: ValidationEvidence | None = None

    def __post_init__(self) -> None:
        if not self.assessment_id.strip() or not self.outputs:
            raise ValueError("assessment identity and outputs are required")
        if self.status is ValidationStatus.VALIDATED and (
            self.evidence is None or not self.evidence.meets_release_gate()
        ):
            raise ValueError("validated status requires release-gate evidence")


class AssessmentRegistry:
    def __init__(self) -> None:
        self._definitions: dict[str, AssessmentDefinition] = {}

    def register(self, definition: AssessmentDefinition) -> None:
        if definition.assessment_id in self._definitions:
            raise ValueError("assessment identifier already registered")
        self._definitions[definition.assessment_id] = definition

    def catalog(self) -> tuple[AssessmentDefinition, ...]:
        return tuple(self._definitions[key] for key in sorted(self._definitions))
