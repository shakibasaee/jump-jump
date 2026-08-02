"""Assessment validation evidence gates."""

import pytest

from fitness_coach.assessments import (
    AssessmentDefinition,
    AssessmentRegistry,
    ValidationEvidence,
    ValidationStatus,
)


def test_validated_assessment_requires_release_evidence() -> None:
    weak = ValidationEvidence(
        protocol_version="1",
        dataset_version="pilot",
        subject_count=20,
        subject_disjoint_test=True,
        inter_rater_agreement=0.9,
        criterion_validity=0.9,
        report_uri="reports/pilot.md",
    )
    with pytest.raises(ValueError, match="release-gate"):
        AssessmentDefinition(
            assessment_id="mobility",
            display_name="Mobility observation",
            protocol_version="1",
            outputs=("range_of_motion",),
            status=ValidationStatus.VALIDATED,
            evidence=weak,
        )

    strong = ValidationEvidence(
        protocol_version="1",
        dataset_version="frozen-v2",
        subject_count=120,
        subject_disjoint_test=True,
        inter_rater_agreement=0.85,
        criterion_validity=0.82,
        report_uri="reports/validation-v1.md",
    )
    definition = AssessmentDefinition(
        assessment_id="mobility",
        display_name="Mobility observation",
        protocol_version="1",
        outputs=("range_of_motion",),
        status=ValidationStatus.VALIDATED,
        evidence=strong,
    )
    registry = AssessmentRegistry()
    registry.register(definition)
    assert registry.catalog() == (definition,)
    with pytest.raises(ValueError, match="already registered"):
        registry.register(definition)
