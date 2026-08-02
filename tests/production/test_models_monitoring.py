"""Model lifecycle, shadow evaluation, data quality, drift, and alerts."""

from pathlib import Path

import pytest

from fitness_coach.production.model_registry import (
    ExperimentRun,
    ModelStage,
    RegisteredModel,
    ShadowEvaluator,
    ShadowObservation,
    SQLiteModelRegistry,
    route_model,
)
from fitness_coach.production.monitoring import (
    AlertRule,
    AlertSeverity,
    DataQualityMonitor,
    DataQualitySample,
    DriftMonitor,
    DriftReference,
    ProductionCounters,
    evaluate_alerts,
)


def model(version: str) -> RegisteredModel:
    return RegisteredModel(
        model_id="phase-model",
        version=version,
        checkpoint_sha256="a" * 64,
        stage=ModelStage.CANDIDATE,
        metadata={"format": "onnx"},
    )


def test_registry_tracks_experiments_rollouts_routes_and_rollback(
    tmp_path: Path,
) -> None:
    registry = SQLiteModelRegistry(tmp_path / "control.sqlite3")
    first = registry.register(model("1"))
    second = registry.register(model("2"))
    assert registry.get(first).metadata == {"format": "onnx"}
    registry.record_experiment(
        ExperimentRun(
            run_id="run-1",
            model_key=second,
            dataset_version="pilot-v1",
            git_revision="abc123",
            parameters={"epochs": 3},
            metrics={"phase_f1": 0.8},
        )
    )
    initial = registry.deploy("squat", active_model=first)
    rollout = registry.deploy(
        "squat",
        active_model=first,
        candidate_model=second,
        rollout_percent=50,
        shadow_enabled=True,
    )
    assert rollout.revision == initial.revision + 1
    route = route_model(rollout, "stable-session")
    assert route.primary_model in {first, second}
    assert route_model(rollout, "stable-session") == route
    assert registry.rollback("squat").active_model == first

    with pytest.raises(ValueError):
        registry.deploy("squat", active_model=first, rollout_percent=101)
    with pytest.raises(ValueError):
        registry.register(model("1"))


def test_shadow_evaluator_never_selects_served_output() -> None:
    evaluator = ShadowEvaluator(window_size=2)
    assert evaluator.snapshot().examples == 0
    evaluator.observe(
        ShadowObservation(
            primary_label="up",
            shadow_label="down",
            expected_label="up",
            primary_latency_ms=2,
            shadow_latency_ms=4,
        )
    )
    snapshot = evaluator.snapshot()
    assert snapshot.agreement_rate == 0
    assert snapshot.primary_accuracy == 1
    assert snapshot.shadow_accuracy == 0
    assert snapshot.mean_shadow_latency_delta_ms == 2
    with pytest.raises(ValueError):
        evaluator.observe(
            ShadowObservation(
                primary_label="up",
                shadow_label="up",
                primary_latency_ms=-1,
                shadow_latency_ms=1,
            )
        )


def test_quality_drift_alerts_and_prometheus_rendering() -> None:
    quality = DataQualityMonitor(window_size=10)
    assert quality.snapshot().samples == 0
    quality.observe(
        DataQualitySample(
            landmark_coverage=0.8,
            mean_confidence=0.7,
            abstained=True,
            camera_valid=False,
            tracking_failure=False,
        )
    )
    assert quality.snapshot().abstention_rate == 1

    drift = DriftMonitor(
        DriftReference(
            means={"hip_velocity": 0},
            standard_deviations={"hip_velocity": 1},
            minimum_samples=2,
        ),
        standardized_shift_threshold=1,
        window_size=10,
    )
    drift.observe({"hip_velocity": 2})
    assert not drift.report().drifted
    drift.observe({"hip_velocity": 2})
    assert drift.report().shifted_features == ("hip_velocity",)

    rules = (
        AlertRule(
            rule_id="abstention-high",
            metric="abstention_rate",
            threshold=0.5,
            severity=AlertSeverity.WARNING,
        ),
    )
    assert evaluate_alerts({"abstention_rate": 1}, rules)[0].rule_id == (
        "abstention-high"
    )
    counters = ProductionCounters()
    counters.increment("frames-total")
    counters.gauge("latency_ms", 3.5)
    assert "fitness_coach_frames_total 1" in counters.prometheus()
