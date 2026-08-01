"""Dataset validation, split, CLI, and agreement tests."""

import json
from pathlib import Path

import pytest

from fitness_coach.dataset.cli import main
from fitness_coach.dataset.schema import (
    EXERCISE_FORM_ERRORS,
    EXERCISE_PHASES,
    DatasetSplit,
)
from fitness_coach.dataset.tools import (
    canonical_sha256,
    form_label_agreement,
    generate_subject_disjoint_splits,
    load_annotation,
    load_manifest,
    validate_dataset,
)

ROOT = Path(__file__).parents[2]
EXAMPLE = ROOT / "dataset" / "examples"
MANIFEST = EXAMPLE / "manifest.json"
ANNOTATIONS = sorted((EXAMPLE / "annotations").glob("*.json"))


def test_dataset_validation_allows_only_missing_example_media() -> None:
    manifest, issues = validate_dataset(MANIFEST, require_files=False)
    assert manifest.dataset_name == "jump_jump_pilot_example"
    assert issues == ()

    _, strict_issues = validate_dataset(MANIFEST)
    assert len(strict_issues) == 4
    assert all(item.startswith("missing video:") for item in strict_issues)


def test_dataset_validation_checks_annotation_trial_and_duration(
    tmp_path: Path,
) -> None:
    data = json.loads(MANIFEST.read_text(encoding="utf-8"))
    data["trials"] = [data["trials"][0]]
    data["sessions"] = [data["sessions"][0]]
    data["participants"] = [data["participants"][0]]
    data["trials"][0]["duration_ms"] = 1000
    data["trials"][0]["annotation_paths"] = ["wrong.json", "missing.json"]
    wrong = json.loads(ANNOTATIONS[0].read_text(encoding="utf-8"))
    wrong["trial_id"] = "trial999"
    wrong["phases"][0]["phase_id"] = "descent"
    wrong["form_errors"][0]["label"] = "hip_sag"
    (tmp_path / "wrong.json").write_text(json.dumps(wrong), encoding="utf-8")
    local_manifest = tmp_path / "manifest.json"
    local_manifest.write_text(json.dumps(data), encoding="utf-8")

    _, issues = validate_dataset(local_manifest, require_files=False)
    assert "annotation trial mismatch: wrong.json" in issues
    assert "invalid squat phase labels in wrong.json: descent" in issues
    assert "invalid squat form labels in wrong.json: hip_sag" in issues
    assert "annotation exceeds trial duration: wrong.json" in issues
    assert "missing annotation: missing.json" in issues


def test_cvat_vocabulary_matches_validated_labels() -> None:
    vocabulary = json.loads(
        (ROOT / "dataset" / "cvat" / "labels-v1.json").read_text(encoding="utf-8")
    )
    assert {
        exercise: set(labels) for exercise, labels in vocabulary["phase_values"].items()
    } == {exercise: set(labels) for exercise, labels in EXERCISE_PHASES.items()}
    assert {
        exercise: set(labels)
        for exercise, labels in vocabulary["form_error_values"].items()
    } == {exercise: set(labels) for exercise, labels in EXERCISE_FORM_ERRORS.items()}


def test_subject_splits_are_deterministic_disjoint_and_difficult() -> None:
    manifest = load_manifest(MANIFEST)
    first = generate_subject_disjoint_splits(manifest, seed="stable")
    second = generate_subject_disjoint_splits(manifest, seed="stable")

    assert first.assignments == second.assignments
    assert len({item.participant_id for item in first.assignments}) == 4
    assert {item.split for item in first.assignments} == set(DatasetSplit)
    difficult = {
        item.participant_id
        for item in first.assignments
        if item.split is DatasetSplit.DIFFICULT_TEST
    }
    assert difficult == {"p004"}
    assert first.source_manifest_sha256 == canonical_sha256(
        manifest.model_dump(mode="json", exclude_none=True)
    )


def test_split_rejects_too_few_or_missing_difficult_subjects() -> None:
    manifest = load_manifest(MANIFEST)
    too_few = manifest.model_copy(
        update={
            "participants": manifest.participants[:3],
            "sessions": manifest.sessions[:3],
            "trials": manifest.trials[:3],
        }
    )
    with pytest.raises(ValueError, match="at least four"):
        generate_subject_disjoint_splits(too_few)

    no_failures = manifest.model_copy(
        update={
            "trials": tuple(
                trial.model_copy(update={"deliberate_failure_cases": ()})
                for trial in manifest.trials
            )
        }
    )
    with pytest.raises(ValueError, match="deliberate failure"):
        generate_subject_disjoint_splits(no_failures)


def test_form_label_agreement_reports_prevalence_and_kappa() -> None:
    annotations = [load_annotation(path) for path in ANNOTATIONS]
    report = form_label_agreement(annotations)
    labels = {item.label: item for item in report.labels}

    assert report.annotation_files == 2
    assert report.comparable_trials == 1
    assert labels["insufficient_depth"].cohens_kappa == pytest.approx(1)
    assert labels["knee_inward"].cohens_kappa == pytest.approx(-1)
    assert labels["knee_inward"].positive_prevalence == pytest.approx(0.5)

    empty = form_label_agreement([annotations[0]], labels=["heel_lift"])
    assert empty.labels == ()


def test_cli_validate_schema_split_and_agreement(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    schemas = tmp_path / "schemas"
    split = tmp_path / "splits.json"
    agreement = tmp_path / "agreement.json"

    assert main(["validate", str(MANIFEST), "--allow-missing-videos"]) == 0
    assert '"valid": true' in capsys.readouterr().out
    assert main(["schema", "--output-directory", str(schemas)]) == 0
    assert (schemas / "dataset-manifest.schema.json").is_file()
    assert (schemas / "trial-annotation.schema.json").is_file()
    assert (schemas / "split-manifest.schema.json").is_file()
    assert main(["split", str(MANIFEST), "--output", str(split)]) == 0
    assert len(json.loads(split.read_text(encoding="utf-8"))["assignments"]) == 4
    with pytest.raises(FileExistsError, match="already exists"):
        main(["split", str(MANIFEST), "--output", str(split)])

    args = ["agreement", *(str(path) for path in ANNOTATIONS)]
    assert main(args) == 0
    assert '"comparable_trials": 1' in capsys.readouterr().out
    assert main([*args, "--output", str(agreement)]) == 0
    assert json.loads(agreement.read_text(encoding="utf-8"))["labels"]
