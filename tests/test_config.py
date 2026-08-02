"""Tests for the application configuration boundary."""

import pytest
from pydantic import ValidationError

from fitness_coach.config import (
    DEFAULT_EXERCISE_CONFIG_DIRECTORY,
    Environment,
    LogLevel,
    Settings,
    StorageBackend,
)


def test_settings_have_safe_development_defaults() -> None:
    settings = Settings(_env_file=None)

    assert settings.environment is Environment.DEVELOPMENT
    assert settings.log_level is LogLevel.INFO
    assert settings.log_json is False
    assert settings.service_name == "fitness-coach"
    assert settings.exercise_config_directory == DEFAULT_EXERCISE_CONFIG_DIRECTORY
    assert settings.session_rest_after_ms == 30_000
    assert settings.api_host == "127.0.0.1"
    assert settings.api_port == 8000
    assert settings.allowed_hosts == ("127.0.0.1", "localhost", "testserver")
    assert settings.api_max_request_bytes == 1_000_000
    assert settings.api_graceful_shutdown_seconds == 10


def test_settings_read_prefixed_environment_variables(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("FITNESS_COACH_ENVIRONMENT", "test")
    monkeypatch.setenv("FITNESS_COACH_LOG_LEVEL", "DEBUG")
    monkeypatch.setenv("FITNESS_COACH_LOG_JSON", "true")
    monkeypatch.setenv("FITNESS_COACH_SESSION_REST_AFTER_MS", "45000")

    settings = Settings(_env_file=None)

    assert settings.environment is Environment.TEST
    assert settings.log_level is LogLevel.DEBUG
    assert settings.log_json is True
    assert settings.session_rest_after_ms == 45_000


def test_settings_reject_empty_service_name() -> None:
    with pytest.raises(ValidationError):
        Settings(service_name="", _env_file=None)


def test_settings_reject_non_positive_session_rest() -> None:
    with pytest.raises(ValidationError):
        Settings(session_rest_after_ms=0, _env_file=None)


def test_settings_reject_invalid_api_port() -> None:
    with pytest.raises(ValidationError):
        Settings(api_port=0, _env_file=None)


def test_settings_reject_empty_allowed_hosts_when_resolved() -> None:
    settings = Settings(api_allowed_hosts=" , ", _env_file=None)
    with pytest.raises(ValueError, match="at least one"):
        _ = settings.allowed_hosts


def test_production_requires_authentication_and_durable_storage() -> None:
    with pytest.raises(ValidationError, match="durable storage"):
        Settings(environment=Environment.PRODUCTION, _env_file=None)
    with pytest.raises(ValidationError, match="authentication"):
        Settings(
            environment=Environment.PRODUCTION,
            storage_backend=StorageBackend.SQLITE,
            _env_file=None,
        )


def test_drift_reference_is_validated_during_settings_load() -> None:
    settings = Settings(
        drift_reference_json=(
            '{"means":{"landmark_coverage":0.9},'
            '"standard_deviations":{"landmark_coverage":0.1}}'
        ),
        _env_file=None,
    )
    assert settings.drift_reference is not None
    with pytest.raises(ValidationError, match="valid JSON"):
        Settings(drift_reference_json="not-json", _env_file=None)
