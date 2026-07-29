"""Command-line entry point for foundation diagnostics."""

import argparse
import json
from collections.abc import Sequence

import structlog

from fitness_coach import __version__
from fitness_coach.config import Settings
from fitness_coach.logging import configure_logging


def build_parser() -> argparse.ArgumentParser:
    """Build the application argument parser."""

    parser = argparse.ArgumentParser(
        prog="fitness-coach",
        description="Human movement analysis application",
    )
    parser.add_argument(
        "--json",
        action="store_true",
        help="print machine-readable application information",
    )
    parser.add_argument(
        "--version",
        action="version",
        version=f"%(prog)s {__version__}",
    )
    return parser


def application_info(settings: Settings) -> dict[str, str]:
    """Return non-sensitive runtime information for diagnostics."""

    return {
        "environment": settings.environment.value,
        "service": settings.service_name,
        "status": "ready",
        "version": __version__,
    }


def main(argv: Sequence[str] | None = None) -> int:
    """Run the command-line application."""

    args = build_parser().parse_args(argv)
    settings = Settings()
    configure_logging(settings)
    info = application_info(settings)

    if args.json:
        print(json.dumps(info, sort_keys=True))
    else:
        structlog.get_logger(settings.service_name).info("application_ready", **info)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

