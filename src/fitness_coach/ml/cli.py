"""CLI for Phase 5 feature datasets, schemas, and baseline inspection."""

from __future__ import annotations

import argparse
import json
from collections.abc import Sequence
from pathlib import Path

from fitness_coach.dataset.schema import DatasetManifest, SplitManifest, TrialAnnotation
from fitness_coach.evaluation.pose_schema import PoseTrace
from fitness_coach.ml.dataset import (
    TrialLearningInput,
    WindowDataset,
    build_window_dataset,
)
from fitness_coach.ml.schema import (
    FeatureDatasetManifest,
    ModelArtifactMetadata,
    PredictionRecord,
)


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="fitness-coach-ml")
    commands = parser.add_subparsers(dest="command", required=True)
    build = commands.add_parser("build-features")
    build.add_argument("manifest", type=Path)
    build.add_argument("--output", type=Path, required=True)
    inspect = commands.add_parser("inspect")
    inspect.add_argument("dataset", type=Path)
    schema = commands.add_parser("schema")
    schema.add_argument("--output-directory", type=Path, required=True)
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    if args.command == "build-features":
        specification = FeatureDatasetManifest.model_validate_json(
            args.manifest.read_text(encoding="utf-8")
        )
        root = args.manifest.parent
        dataset = DatasetManifest.model_validate_json(
            (root / specification.dataset_manifest_path).read_text(encoding="utf-8")
        )
        splits = SplitManifest.model_validate_json(
            (root / specification.split_manifest_path).read_text(encoding="utf-8")
        )
        inputs = tuple(
            TrialLearningInput(
                trial_id=source.trial_id,
                trace=PoseTrace.model_validate_json(
                    (root / source.trace_path).read_text(encoding="utf-8")
                ),
                annotation=TrialAnnotation.model_validate_json(
                    (root / source.annotation_path).read_text(encoding="utf-8")
                ),
            )
            for source in specification.sources
        )
        for item in inputs:
            if item.trace.backend_id != specification.pose_backend_id:
                raise ValueError(f"unexpected pose backend for {item.trial_id}")
        result = build_window_dataset(
            dataset,
            splits,
            inputs,
            window_frames=specification.window_frames,
            stride_frames=specification.stride_frames,
            confidence_threshold=specification.confidence_threshold,
            require_adjudicated=specification.require_adjudicated,
        )
        result.save(args.output)
        return 0
    if args.command == "inspect":
        window_dataset = WindowDataset.load(args.dataset)
        print(
            json.dumps(
                {
                    "windows": window_dataset.windows,
                    "window_frames": int(window_dataset.features.shape[1]),
                    "feature_count": int(window_dataset.features.shape[2]),
                    "participants": len(set(window_dataset.participant_ids)),
                    "splits": sorted(set(window_dataset.splits)),
                },
                indent=2,
            )
        )
        return 0
    args.output_directory.mkdir(parents=True, exist_ok=True)
    _write_schema(
        args.output_directory / "feature-dataset.schema.json", FeatureDatasetManifest
    )
    _write_schema(
        args.output_directory / "prediction-record.schema.json", PredictionRecord
    )
    _write_schema(
        args.output_directory / "model-artifact.schema.json", ModelArtifactMetadata
    )
    return 0


def _write_schema(
    path: Path,
    model: type[FeatureDatasetManifest]
    | type[PredictionRecord]
    | type[ModelArtifactMetadata],
) -> None:
    path.write_text(
        json.dumps(model.model_json_schema(), indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )


if __name__ == "__main__":
    raise SystemExit(main())
