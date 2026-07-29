"""Tests for the application configuration boundary."""

import pytest
from pydantic import ValidationError

from fitness_coach.config import Environment, LogLevel, Settings


def test_settings_have_safe_development_defaults() -> None:
    settings = Settings(_env_file=None)

    assert settings.environment is Environment.DEVELOPMENT
    assert settings.log_level is LogLevel.INFO
    assert settings.log_json is False
    assert settings.service_name == "fitness-coach"


def test_settings_read_prefixed_environment_variables(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("FITNESS_COACH_ENVIRONMENT", "test")
    monkeypatch.setenv("FITNESS_COACH_LOG_LEVEL", "DEBUG")
    monkeypatch.setenv("FITNESS_COACH_LOG_JSON", "true")

    settings = Settings(_env_file=None)

    assert settings.environment is Environment.TEST
    assert settings.log_level is LogLevel.DEBUG
    assert settings.log_json is True


def test_settings_reject_empty_service_name() -> None:
    with pytest.raises(ValidationError):
        Settings(service_name="", _env_file=None)

