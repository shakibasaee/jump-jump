"""Command-line interface for Phase 4 pose-pipeline validation."""

from __future__ import annotations

import argparse
import json
from collections.abc import Sequence
from pathlib import Path

from fitness_coach.domain import InferenceDevice
from fitness_coach.evaluation.pose_benchmark import (
    evaluate_benchmark,
    render_markdown,
    write_report_json,
)
from fitness_coach.evaluation.pose_mmpose import extract_mmpose_video
from fitness_coach.evaluation.pose_schema import (
    BackendFamily,
    PoseBenchmarkManifest,
    PoseTrace,
)
from fitness_coach.evaluation.pose_video import extract_mediapipe_video, write_trace


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="fitness-coach-pose-benchmark")
    commands = parser.add_subparsers(dest="command", required=True)

    evaluate = commands.add_parser("evaluate", help="evaluate canonical pose traces")
    evaluate.add_argument("manifest", type=Path)
    evaluate.add_argument("--json-output", type=Path)
    evaluate.add_argument("--markdown-output", type=Path)
    evaluate.add_argument("--allow-missing-videos", action="store_true")
    evaluate.add_argument(
        "--publish",
        action="store_true",
        help="fail unless all real-evidence publication gates pass",
    )

    extract = commands.add_parser(
        "extract-mediapipe", help="run MediaPipe VIDEO mode on one real video"
    )
    extract.add_argument("video", type=Path)
    extract.add_argument("--model", type=Path, required=True)
    extract.add_argument("--output", type=Path, required=True)
    extract.add_argument("--backend-id", default="mediapipe_lite")
    extract.add_argument("--model-name", default="MediaPipe Pose Landmarker Lite")
    extract.add_argument("--device", choices=[item.value for item in InferenceDevice])
    extract.add_argument("--mirrored", action="store_true")
    extract.add_argument("--warmup-frames", type=int, default=10)

    mmpose = commands.add_parser(
        "extract-mmpose", help="run an MMPose model on one real video"
    )
    mmpose.add_argument("video", type=Path)
    mmpose.add_argument("--pose2d", required=True)
    mmpose.add_argument("--checkpoint", type=Path, required=True)
    mmpose.add_argument("--output", type=Path, required=True)
    mmpose.add_argument("--backend-id", required=True)
    mmpose.add_argument(
        "--family",
        choices=["rtmpose", "rtmw", "offline_model"],
        required=True,
    )
    mmpose.add_argument("--model-name", required=True)
    mmpose.add_argument("--model-version", required=True)
    mmpose.add_argument("--device", default="cpu")
    mmpose.add_argument("--mirrored", action="store_true")
    mmpose.add_argument("--warmup-frames", type=int, default=10)

    schema = commands.add_parser("schema", help="write benchmark JSON schemas")
    schema.add_argument("--output-directory", type=Path, required=True)
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    if args.command == "extract-mediapipe":
        if args.warmup_frames < 0:
            raise ValueError("--warmup-frames must be non-negative")
        trace = extract_mediapipe_video(
            args.video,
            args.model,
            backend_id=args.backend_id,
            model_name=args.model_name,
            inference_device=InferenceDevice(args.device or "cpu"),
            mirrored=args.mirrored,
            warmup_frames=args.warmup_frames,
        )
        write_trace(args.output, trace)
        return 0
    if args.command == "extract-mmpose":
        if args.warmup_frames < 0:
            raise ValueError("--warmup-frames must be non-negative")
        trace = extract_mmpose_video(
            args.video,
            pose2d=args.pose2d,
            checkpoint=args.checkpoint,
            backend_id=args.backend_id,
            backend_family=BackendFamily(args.family),
            model_name=args.model_name,
            model_version=args.model_version,
            device=args.device,
            mirrored=args.mirrored,
            warmup_frames=args.warmup_frames,
        )
        write_trace(args.output, trace)
        return 0
    if args.command == "schema":
        output = args.output_directory
        output.mkdir(parents=True, exist_ok=True)
        _write_schema(
            output / "pose-benchmark-manifest.schema.json",
            PoseBenchmarkManifest.model_json_schema(),
        )
        _write_schema(output / "pose-trace.schema.json", PoseTrace.model_json_schema())
        return 0

    report = evaluate_benchmark(
        args.manifest,
        require_videos=not args.allow_missing_videos,
    )
    if args.publish and not report.publishable:
        print(
            json.dumps(
                {
                    "publishable": False,
                    "issues": [
                        *report.validation_issues,
                        *report.publication_issues,
                    ],
                },
                indent=2,
            )
        )
        return 2
    if args.json_output:
        write_report_json(args.json_output, report)
    if args.markdown_output:
        args.markdown_output.parent.mkdir(parents=True, exist_ok=True)
        args.markdown_output.write_text(render_markdown(report), encoding="utf-8")
    if not args.json_output and not args.markdown_output:
        print(json.dumps(report.as_dict(), indent=2, sort_keys=True))
    return 0


def _write_schema(path: Path, value: object) -> None:
    path.write_text(
        json.dumps(value, indent=2, sort_keys=True) + "\n", encoding="utf-8"
    )


if __name__ == "__main__":
    raise SystemExit(main())
