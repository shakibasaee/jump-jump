"""Command-line tools for Phase 3 dataset operations."""

from __future__ import annotations

import argparse
import json
from collections.abc import Sequence
from pathlib import Path

from fitness_coach.dataset.schema import DatasetManifest, SplitManifest, TrialAnnotation
from fitness_coach.dataset.tools import (
    form_label_agreement,
    generate_subject_disjoint_splits,
    load_annotation,
    load_manifest,
    validate_dataset,
)


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="fitness-coach-dataset")
    commands = parser.add_subparsers(dest="command", required=True)

    validate = commands.add_parser("validate", help="validate a dataset manifest")
    validate.add_argument("manifest", type=Path)
    validate.add_argument("--allow-missing-videos", action="store_true")

    split = commands.add_parser("split", help="create immutable subject splits")
    split.add_argument("manifest", type=Path)
    split.add_argument("--output", type=Path, required=True)
    split.add_argument("--seed", default="phase3-v1")

    agreement = commands.add_parser(
        "agreement", help="measure form-label inter-rater agreement"
    )
    agreement.add_argument("annotations", nargs="+", type=Path)
    agreement.add_argument("--output", type=Path)

    schema = commands.add_parser("schema", help="write JSON schemas")
    schema.add_argument("--output-directory", type=Path, required=True)
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    if args.command == "validate":
        manifest, issues = validate_dataset(
            args.manifest, require_files=not args.allow_missing_videos
        )
        print(
            json.dumps(
                {
                    "dataset": manifest.dataset_name,
                    "version": manifest.dataset_version,
                    "valid": not issues,
                    "issues": issues,
                },
                indent=2,
            )
        )
        return 1 if issues else 0
    if args.command == "split":
        if args.output.exists():
            raise FileExistsError(
                "split output already exists; bump the dataset version instead"
            )
        result = generate_subject_disjoint_splits(
            load_manifest(args.manifest), seed=args.seed
        )
        _write_json(args.output, result.model_dump(mode="json"))
        return 0
    if args.command == "agreement":
        report = form_label_agreement(
            [load_annotation(path) for path in args.annotations]
        ).as_dict()
        rendered = json.dumps(report, indent=2, sort_keys=True) + "\n"
        if args.output:
            args.output.write_text(rendered, encoding="utf-8")
        else:
            print(rendered, end="")
        return 0
    output = args.output_directory
    output.mkdir(parents=True, exist_ok=True)
    _write_json(
        output / "dataset-manifest.schema.json", DatasetManifest.model_json_schema()
    )
    _write_json(
        output / "trial-annotation.schema.json", TrialAnnotation.model_json_schema()
    )
    _write_json(
        output / "split-manifest.schema.json", SplitManifest.model_json_schema()
    )
    return 0


def _write_json(path: Path, value: object) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        json.dumps(value, indent=2, sort_keys=True) + "\n", encoding="utf-8"
    )


if __name__ == "__main__":
    raise SystemExit(main())
