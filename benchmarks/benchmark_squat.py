"""Measure canonical squat analyzer throughput without camera or ML latency."""

import argparse
import json
from dataclasses import asdict
from pathlib import Path

from fitness_coach.domain import Landmark, LandmarkName, PoseFrame
from fitness_coach.config import DEFAULT_EXERCISE_CONFIG_DIRECTORY
from fitness_coach.evaluation import benchmark_operation
from fitness_coach.exercises import load_exercise_spec
from fitness_coach.exercises.squat import SquatAnalyzer


def standing_pose(timestamp_ms: int) -> PoseFrame:
    """Create a deterministic, fully visible standing pose."""

    coordinates = {
        LandmarkName.LEFT_SHOULDER: (0.4, 0.2),
        LandmarkName.RIGHT_SHOULDER: (0.6, 0.2),
        LandmarkName.LEFT_HIP: (0.4, 0.4),
        LandmarkName.RIGHT_HIP: (0.6, 0.4),
        LandmarkName.LEFT_KNEE: (0.4, 0.6),
        LandmarkName.RIGHT_KNEE: (0.6, 0.6),
        LandmarkName.LEFT_ANKLE: (0.4, 0.8),
        LandmarkName.RIGHT_ANKLE: (0.6, 0.8),
    }
    return PoseFrame(
        timestamp_ms=timestamp_ms,
        landmarks={
            name: Landmark(name=name, x=x, y=y) for name, (x, y) in coordinates.items()
        },
    )


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--iterations", type=int, default=10_000)
    args = parser.parse_args()
    spec = load_exercise_spec(DEFAULT_EXERCISE_CONFIG_DIRECTORY / "squat.toml")
    analyzer = SquatAnalyzer(spec)
    result = benchmark_operation(
        lambda index: analyzer.process(standing_pose(index)),
        iterations=args.iterations,
        warmup=100,
    )
    print(json.dumps(asdict(result), indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
