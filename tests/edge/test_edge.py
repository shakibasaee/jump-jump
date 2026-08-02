"""Edge benchmark, export planning, and quantization gate tests."""

from pathlib import Path

import pytest

from fitness_coach.edge import (
    EdgeTarget,
    ExportFormat,
    ExportRequest,
    Precision,
    benchmark_callable,
    build_export_plan,
    compare_quantization,
    export_model,
)


def test_all_targets_have_explicit_export_and_precision_plans() -> None:
    plans = {target: build_export_plan(target) for target in EdgeTarget}
    assert plans[EdgeTarget.BROWSER].formats == (ExportFormat.ONNX,)
    assert plans[EdgeTarget.ANDROID].formats == (ExportFormat.TFLITE,)
    assert plans[EdgeTarget.IOS].formats == (ExportFormat.CORE_ML,)
    assert Precision.INT8 in plans[EdgeTarget.JETSON].precisions
    assert plans[EdgeTarget.DESKTOP].requires_representative_dataset


def test_benchmark_records_distribution_throughput_and_memory() -> None:
    report = benchmark_callable(
        lambda value: sum(value),
        (1, 2, 3),
        target=EdgeTarget.DESKTOP,
        model_version="phase:1",
        precision="fp32",
        samples=5,
        warmup_samples=1,
    )
    assert report.samples == 5
    assert report.p95_latency_ms >= report.median_latency_ms
    assert report.throughput_fps > 0
    assert report.peak_python_memory_bytes >= 0


def test_quantization_requires_quality_gate_and_reports_tradeoffs() -> None:
    accepted = compare_quantization(
        baseline_metric=0.9,
        candidate_metric=0.895,
        baseline_latency_ms=10,
        candidate_latency_ms=6,
        baseline_size_bytes=100,
        candidate_size_bytes=30,
        maximum_metric_drop=0.01,
    )
    assert accepted.accepted
    assert accepted.latency_reduction_fraction == pytest.approx(0.4)
    assert accepted.size_reduction_fraction == pytest.approx(0.7)
    rejected = compare_quantization(
        baseline_metric=0.9,
        candidate_metric=0.8,
        baseline_latency_ms=10,
        candidate_latency_ms=4,
        baseline_size_bytes=100,
        candidate_size_bytes=20,
        maximum_metric_drop=0.01,
    )
    assert not rejected.accepted


def test_edge_validation_rejects_invalid_runs() -> None:
    with pytest.raises(ValueError):
        benchmark_callable(
            lambda value: value,
            1,
            target=EdgeTarget.BROWSER,
            model_version="1",
            precision="fp32",
            samples=1,
        )


def test_export_backend_artifact_is_checked_and_hashed(tmp_path: Path) -> None:
    class Backend:
        def export(self, request: ExportRequest) -> None:
            request.output_path.write_bytes(b"model-content")

    request = ExportRequest(
        model_key="phase:1",
        target=EdgeTarget.JETSON,
        output_path=tmp_path / "phase.onnx",
        export_format=ExportFormat.ONNX,
        precision=Precision.INT8,
        representative_dataset_version="train-v2",
    )
    artifact = export_model(request, Backend())
    assert artifact.size_bytes == len(b"model-content")
    assert len(artifact.sha256) == 64

    with pytest.raises(ValueError, match="representative"):
        export_model(
            ExportRequest(
                model_key="phase:1",
                target=EdgeTarget.JETSON,
                output_path=tmp_path / "missing.onnx",
                export_format=ExportFormat.ONNX,
                precision=Precision.INT8,
            ),
            Backend(),
        )
    with pytest.raises(ValueError):
        compare_quantization(
            baseline_metric=1,
            candidate_metric=1,
            baseline_latency_ms=0,
            candidate_latency_ms=1,
            baseline_size_bytes=1,
            candidate_size_bytes=1,
            maximum_metric_drop=0,
        )
