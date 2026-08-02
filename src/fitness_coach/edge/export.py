"""Target-aware export plans and quality gates for reduced precision models."""

import hashlib
from dataclasses import dataclass
from enum import StrEnum
from pathlib import Path
from typing import Protocol, runtime_checkable

from fitness_coach.edge.benchmark import EdgeTarget


class ExportFormat(StrEnum):
    ONNX = "onnx"
    TFLITE = "tflite"
    CORE_ML = "coreml"


class Precision(StrEnum):
    FP32 = "fp32"
    FP16 = "fp16"
    INT8 = "int8"


@dataclass(frozen=True, slots=True, kw_only=True)
class ExportPlan:
    target: EdgeTarget
    formats: tuple[ExportFormat, ...]
    precisions: tuple[Precision, ...]
    requires_representative_dataset: bool
    notes: tuple[str, ...]


@dataclass(frozen=True, slots=True, kw_only=True)
class ExportRequest:
    model_key: str
    target: EdgeTarget
    output_path: Path
    export_format: ExportFormat
    precision: Precision
    representative_dataset_version: str | None = None


@dataclass(frozen=True, slots=True, kw_only=True)
class ExportArtifact:
    model_key: str
    target: EdgeTarget
    path: Path
    export_format: ExportFormat
    precision: Precision
    sha256: str
    size_bytes: int


@runtime_checkable
class ModelExportBackend(Protocol):
    def export(self, request: ExportRequest) -> None: ...


def export_model(
    request: ExportRequest, backend: ModelExportBackend
) -> ExportArtifact:
    """Run a framework adapter and verify the resulting immutable artifact."""

    plan = build_export_plan(request.target)
    if (
        request.export_format not in plan.formats
        or request.precision not in plan.precisions
    ):
        raise ValueError("format or precision is unsupported for this target")
    if (
        request.precision is Precision.INT8
        and not request.representative_dataset_version
    ):
        raise ValueError("INT8 export requires a representative dataset version")
    request.output_path.parent.mkdir(parents=True, exist_ok=True)
    backend.export(request)
    if not request.output_path.is_file():
        raise RuntimeError("export backend did not produce the requested artifact")
    digest = hashlib.sha256(request.output_path.read_bytes()).hexdigest()
    return ExportArtifact(
        model_key=request.model_key,
        target=request.target,
        path=request.output_path,
        export_format=request.export_format,
        precision=request.precision,
        sha256=digest,
        size_bytes=request.output_path.stat().st_size,
    )


def build_export_plan(target: EdgeTarget) -> ExportPlan:
    plans = {
        EdgeTarget.BROWSER: ExportPlan(
            target=target,
            formats=(ExportFormat.ONNX,),
            precisions=(Precision.FP32, Precision.FP16),
            requires_representative_dataset=False,
            notes=("Benchmark WebAssembly and WebGPU separately.",),
        ),
        EdgeTarget.ANDROID: ExportPlan(
            target=target,
            formats=(ExportFormat.TFLITE,),
            precisions=(Precision.FP16, Precision.INT8),
            requires_representative_dataset=True,
            notes=("Report NNAPI delegate and CPU results separately.",),
        ),
        EdgeTarget.IOS: ExportPlan(
            target=target,
            formats=(ExportFormat.CORE_ML,),
            precisions=(Precision.FP16, Precision.INT8),
            requires_representative_dataset=True,
            notes=("Report Neural Engine eligibility and fallback runtime.",),
        ),
        EdgeTarget.DESKTOP: ExportPlan(
            target=target,
            formats=(ExportFormat.ONNX,),
            precisions=(Precision.FP32, Precision.FP16, Precision.INT8),
            requires_representative_dataset=True,
            notes=("Benchmark each execution provider independently.",),
        ),
        EdgeTarget.JETSON: ExportPlan(
            target=target,
            formats=(ExportFormat.ONNX,),
            precisions=(Precision.FP16, Precision.INT8),
            requires_representative_dataset=True,
            notes=("Build TensorRT engines on the deployment JetPack version.",),
        ),
    }
    return plans[target]


@dataclass(frozen=True, slots=True, kw_only=True)
class QuantizationComparison:
    baseline_metric: float
    candidate_metric: float
    metric_delta: float
    baseline_latency_ms: float
    candidate_latency_ms: float
    latency_reduction_fraction: float
    baseline_size_bytes: int
    candidate_size_bytes: int
    size_reduction_fraction: float
    accepted: bool


def compare_quantization(
    *,
    baseline_metric: float,
    candidate_metric: float,
    baseline_latency_ms: float,
    candidate_latency_ms: float,
    baseline_size_bytes: int,
    candidate_size_bytes: int,
    maximum_metric_drop: float,
) -> QuantizationComparison:
    if baseline_latency_ms <= 0 or baseline_size_bytes <= 0:
        raise ValueError("baseline latency and size must be positive")
    if candidate_latency_ms <= 0 or candidate_size_bytes <= 0:
        raise ValueError("candidate latency and size must be positive")
    if maximum_metric_drop < 0:
        raise ValueError("maximum_metric_drop cannot be negative")
    delta = candidate_metric - baseline_metric
    return QuantizationComparison(
        baseline_metric=baseline_metric,
        candidate_metric=candidate_metric,
        metric_delta=delta,
        baseline_latency_ms=baseline_latency_ms,
        candidate_latency_ms=candidate_latency_ms,
        latency_reduction_fraction=(
            baseline_latency_ms - candidate_latency_ms
        )
        / baseline_latency_ms,
        baseline_size_bytes=baseline_size_bytes,
        candidate_size_bytes=candidate_size_bytes,
        size_reduction_fraction=(baseline_size_bytes - candidate_size_bytes)
        / baseline_size_bytes,
        accepted=delta >= -maximum_metric_drop,
    )
