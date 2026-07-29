"""Tests for the diagnostic command-line entry point."""

import json

import pytest

from fitness_coach import __version__
from fitness_coach.cli import application_info, build_parser, main
from fitness_coach.config import Settings


def test_application_info_contains_public_runtime_metadata() -> None:
    info = application_info(Settings(_env_file=None))

    assert info == {
        "environment": "development",
        "service": "fitness-coach",
        "status": "ready",
        "version": __version__,
    }


def test_json_cli_output_is_machine_readable(
    capsys: pytest.CaptureFixture[str],
) -> None:
    assert main(["--json"]) == 0

    output = json.loads(capsys.readouterr().out)
    assert output["status"] == "ready"
    assert output["version"] == __version__


def test_version_flag_reports_package_version(
    capsys: pytest.CaptureFixture[str],
) -> None:
    with pytest.raises(SystemExit, match="0"):
        build_parser().parse_args(["--version"])

    assert capsys.readouterr().out.strip() == f"fitness-coach {__version__}"


def test_human_cli_logs_application_readiness(
    capsys: pytest.CaptureFixture[str],
) -> None:
    assert main([]) == 0

    assert "application_ready" in capsys.readouterr().out
