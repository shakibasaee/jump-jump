"""Command-line access to target export plans and quantization gates."""

import argparse
import json
from collections.abc import Sequence
from dataclasses import asdict

from fitness_coach.edge.benchmark import EdgeTarget
from fitness_coach.edge.export import build_export_plan, compare_quantization


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="fitness-coach-edge")
    subcommands = parser.add_subparsers(dest="command", required=True)
    plan = subcommands.add_parser("plan")
    plan.add_argument("target", choices=[item.value for item in EdgeTarget])
    comparison = subcommands.add_parser("compare-quantization")
    for name in (
        "baseline_metric",
        "candidate_metric",
        "baseline_latency_ms",
        "candidate_latency_ms",
        "maximum_metric_drop",
    ):
        comparison.add_argument(
            f"--{name.replace('_', '-')}", type=float, required=True
        )
    comparison.add_argument("--baseline-size-bytes", type=int, required=True)
    comparison.add_argument("--candidate-size-bytes", type=int, required=True)
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    arguments = build_parser().parse_args(argv)
    if arguments.command == "plan":
        output = asdict(build_export_plan(EdgeTarget(arguments.target)))
    else:
        output = asdict(
            compare_quantization(
                baseline_metric=arguments.baseline_metric,
                candidate_metric=arguments.candidate_metric,
                baseline_latency_ms=arguments.baseline_latency_ms,
                candidate_latency_ms=arguments.candidate_latency_ms,
                baseline_size_bytes=arguments.baseline_size_bytes,
                candidate_size_bytes=arguments.candidate_size_bytes,
                maximum_metric_drop=arguments.maximum_metric_drop,
            )
        )
    print(json.dumps(output, indent=2, default=str))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
