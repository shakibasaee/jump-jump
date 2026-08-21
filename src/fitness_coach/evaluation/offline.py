"""Offline, deterministic evaluation of annotated exercise videos."""

from __future__ import annotations

import argparse
import json
import math
import statistics
from collections import defaultdict
from collections.abc import Sequence
from dataclasses import asdict, dataclass
from itertools import pairwise
from pathlib import Path
from typing import Any

from fitness_coach.ml.schema import PredictionProvenance


@dataclass(frozen=True, slots=True)
class EvaluationMetrics:
    """Aggregate Phase 1 metrics. Missing annotations produce ``None``."""

    videos: int
    rep_count_mae: float | None
    phase_f1: float | None
    boundary_timing_mae_ms: float | None
    joint_angle_mae_degrees: float | None
    form_error_precision: float | None
    form_error_recall: float | None
    confidence_ece: float | None
    end_to_end_latency_p50_ms: float | None
    end_to_end_latency_p95_ms: float | None


def _mean(values: list[float]) -> float | None:
    return statistics.fmean(values) if values else None


def _percentile(values: list[float], percentile: float) -> float | None:
    if not values:
        return None
    ordered = sorted(values)
    return ordered[max(0, math.ceil(len(ordered) * percentile) - 1)]


def _phase_at(phases: list[dict[str, Any]], timestamp_ms: float) -> str | None:
    for phase in phases:
        if phase["start_ms"] <= timestamp_ms < phase["end_ms"]:
            return str(phase["label"])
    return None


def _phase_counts(
    truth: list[dict[str, Any]], prediction: list[dict[str, Any]]
) -> tuple[int, int, int]:
    boundaries = sorted(
        {
            float(item[key])
            for phases in (truth, prediction)
            for item in phases
            for key in ("start_ms", "end_ms")
        }
    )
    tp = fp = fn = 0
    for left, right in pairwise(boundaries):
        midpoint = (left + right) / 2
        expected = _phase_at(truth, midpoint)
        actual = _phase_at(prediction, midpoint)
        weight = max(1, round(right - left))
        if expected is not None and expected == actual:
            tp += weight
        else:
            fp += weight if actual is not None else 0
            fn += weight if expected is not None else 0
    return tp, fp, fn


def _match_nearest(
    expected: list[dict[str, Any]],
    actual: list[dict[str, Any]],
    *,
    tolerance_ms: float,
    same_label: bool = True,
) -> tuple[list[tuple[dict[str, Any], dict[str, Any]]], int, int]:
    remaining = set(range(len(actual)))
    matches: list[tuple[dict[str, Any], dict[str, Any]]] = []
    for target in expected:
        candidates = [
            index
            for index in remaining
            if (not same_label or actual[index].get("label") == target.get("label"))
            and abs(actual[index]["timestamp_ms"] - target["timestamp_ms"])
            <= tolerance_ms
        ]
        if candidates:
            index = min(
                candidates,
                key=lambda item: abs(
                    actual[item]["timestamp_ms"] - target["timestamp_ms"]
                ),
            )
            remaining.remove(index)
            matches.append((target, actual[index]))
    return matches, len(remaining), len(expected) - len(matches)


def evaluate_records(
    records: Sequence[dict[str, Any]], *, match_tolerance_ms: float = 100.0
) -> EvaluationMetrics:
    """Evaluate manifest records containing ground truth and prediction objects."""

    rep_errors: list[float] = []
    phase_tp = phase_fp = phase_fn = 0
    boundary_errors: list[float] = []
    angle_errors: list[float] = []
    form_tp = form_fp = form_fn = 0
    calibration: list[tuple[float, bool]] = []
    latencies: list[float] = []

    for record in records:
        truth = record["ground_truth"]
        prediction = record["prediction"]
        PredictionProvenance.model_validate(prediction.get("provenance"))
        truth_reps = truth.get("rep_timestamps_ms", [])
        predicted_reps = prediction.get("rep_timestamps_ms", [])
        rep_errors.append(float(abs(len(predicted_reps) - len(truth_reps))))

        truth_phases = truth.get("phases", [])
        predicted_phases = prediction.get("phases", [])
        counts = _phase_counts(truth_phases, predicted_phases)
        phase_tp += counts[0]
        phase_fp += counts[1]
        phase_fn += counts[2]
        by_label: dict[str, list[dict[str, Any]]] = defaultdict(list)
        for phase in predicted_phases:
            by_label[str(phase["label"])].append(phase)
        for phase in truth_phases:
            candidates = by_label[str(phase["label"])]
            if candidates:
                closest = min(
                    candidates,
                    key=lambda item: abs(item["start_ms"] - phase["start_ms"]),
                )
                boundary_errors.extend(
                    [
                        abs(float(closest["start_ms"] - phase["start_ms"])),
                        abs(float(closest["end_ms"] - phase["end_ms"])),
                    ]
                )

        matches, _, _ = _match_nearest(
            truth.get("joint_angles", []),
            prediction.get("joint_angles", []),
            tolerance_ms=match_tolerance_ms,
        )
        angle_errors.extend(
            abs(float(actual["degrees"] - expected["degrees"]))
            for expected, actual in matches
        )

        _, false_positives, false_negatives = _match_nearest(
            truth.get("form_errors", []),
            prediction.get("form_errors", []),
            tolerance_ms=match_tolerance_ms,
        )
        matched = len(truth.get("form_errors", [])) - false_negatives
        form_tp += matched
        form_fp += false_positives
        form_fn += false_negatives
        calibration.extend(
            (float(item["confidence"]), bool(item["correct"]))
            for item in prediction.get("confidence_samples", [])
        )
        latencies.extend(float(value) for value in prediction.get("latency_ms", []))

    phase_denominator = 2 * phase_tp + phase_fp + phase_fn
    precision_denominator = form_tp + form_fp
    recall_denominator = form_tp + form_fn
    ece = None
    if calibration:
        weighted_error = 0.0
        for bin_index in range(10):
            lower = bin_index / 10
            upper = (bin_index + 1) / 10
            members = [
                item
                for item in calibration
                if lower <= item[0] <= upper and (bin_index == 9 or item[0] < upper)
            ]
            if members:
                confidence = statistics.fmean(item[0] for item in members)
                accuracy = statistics.fmean(float(item[1]) for item in members)
                weighted_error += len(members) * abs(confidence - accuracy)
        ece = weighted_error / len(calibration)

    return EvaluationMetrics(
        videos=len(records),
        rep_count_mae=_mean(rep_errors),
        phase_f1=None if phase_denominator == 0 else 2 * phase_tp / phase_denominator,
        boundary_timing_mae_ms=_mean(boundary_errors),
        joint_angle_mae_degrees=_mean(angle_errors),
        form_error_precision=(
            None if precision_denominator == 0 else form_tp / precision_denominator
        ),
        form_error_recall=(
            None if recall_denominator == 0 else form_tp / recall_denominator
        ),
        confidence_ece=ece,
        end_to_end_latency_p50_ms=_percentile(latencies, 0.50),
        end_to_end_latency_p95_ms=_percentile(latencies, 0.95),
    )


def load_manifest(path: Path) -> list[dict[str, Any]]:
    """Load and minimally validate a JSON evaluation manifest."""

    data = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(data, dict) or data.get("schema_version") != 1:
        raise ValueError("manifest schema_version must be 1")
    records = data.get("videos")
    if not isinstance(records, list) or not records:
        raise ValueError("manifest videos must be a non-empty list")
    for record in records:
        if (
            not isinstance(record, dict)
            or not {
                "video_path",
                "exercise_id",
                "ground_truth",
                "prediction",
            }
            <= record.keys()
        ):
            raise ValueError("each video needs path, exercise, truth, and prediction")
    return records


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Evaluate offline exercise videos")
    parser.add_argument("manifest", type=Path)
    parser.add_argument("--output", type=Path)
    parser.add_argument("--match-tolerance-ms", type=float, default=100.0)
    args = parser.parse_args(argv)
    if args.match_tolerance_ms < 0:
        parser.error("--match-tolerance-ms must be non-negative")
    result = asdict(
        evaluate_records(
            load_manifest(args.manifest),
            match_tolerance_ms=args.match_tolerance_ms,
        )
    )
    rendered = json.dumps(result, indent=2, sort_keys=True) + "\n"
    if args.output:
        args.output.write_text(rendered, encoding="utf-8")
    else:
        print(rendered, end="")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
