"""Tests for the offline annotated-video scoring runner."""

import json
from pathlib import Path

import pytest

from fitness_coach.evaluation.offline import evaluate_records, load_manifest, main


def record() -> dict[str, object]:
    return {
        "video_path": "clip.mp4",
        "exercise_id": "squat",
        "ground_truth": {
            "rep_timestamps_ms": [1000, 2000],
            "phases": [{"label": "down", "start_ms": 0, "end_ms": 100}],
            "joint_angles": [{"label": "left_knee", "timestamp_ms": 50, "degrees": 90}],
            "form_errors": [{"label": "depth", "timestamp_ms": 50}],
        },
        "prediction": {
            "provenance": {
                "model_id": "squat_heuristic",
                "model_version": "1",
                "feature_schema_version": 1,
                "protocol_version": "1.0.0",
                "dataset_version": "1.0.0",
            },
            "rep_timestamps_ms": [1010],
            "phases": [{"label": "down", "start_ms": 10, "end_ms": 110}],
            "joint_angles": [{"label": "left_knee", "timestamp_ms": 60, "degrees": 94}],
            "form_errors": [
                {"label": "depth", "timestamp_ms": 60},
                {"label": "lean", "timestamp_ms": 70},
            ],
            "confidence_samples": [{"confidence": 0.8, "correct": True}],
            "latency_ms": [10, 20, 30],
        },
    }


def test_evaluate_records_calculates_phase_one_metrics() -> None:
    result = evaluate_records([record()])

    assert result.rep_count_mae == 1
    assert result.phase_f1 == pytest.approx(0.9)
    assert result.boundary_timing_mae_ms == 10
    assert result.joint_angle_mae_degrees == 4
    assert result.form_error_precision == 0.5
    assert result.form_error_recall == 1
    assert result.confidence_ece == pytest.approx(0.2)
    assert result.end_to_end_latency_p50_ms == 20
    assert result.end_to_end_latency_p95_ms == 30


def test_manifest_validation_and_cli_output(tmp_path: Path) -> None:
    manifest = tmp_path / "manifest.json"
    output = tmp_path / "report.json"
    manifest.write_text(
        json.dumps({"schema_version": 1, "videos": [record()]}), encoding="utf-8"
    )

    assert len(load_manifest(manifest)) == 1
    assert main([str(manifest), "--output", str(output)]) == 0
    assert json.loads(output.read_text(encoding="utf-8"))["videos"] == 1

    manifest.write_text(json.dumps({"schema_version": 2}), encoding="utf-8")
    with pytest.raises(ValueError, match="schema_version"):
        load_manifest(manifest)


def test_evaluation_rejects_prediction_without_complete_provenance() -> None:
    incomplete = record()
    prediction = incomplete["prediction"]
    assert isinstance(prediction, dict)
    del prediction["provenance"]

    with pytest.raises(ValueError, match="PredictionProvenance"):
        evaluate_records([incomplete])
