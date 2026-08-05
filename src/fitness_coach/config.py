"""Validated application configuration loaded from environment variables."""

import json
import socket
from enum import StrEnum
from pathlib import Path
from typing import Any

from pydantic import Field, SecretStr, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

DEFAULT_EXERCISE_CONFIG_DIRECTORY = (
    Path(__file__).resolve().parent / "resources" / "exercises"
)
DEFAULT_EXERCISE_CONTENT_DIRECTORY = (
    Path(__file__).resolve().parent / "resources" / "content"
)


class Environment(StrEnum):
    """Supported runtime environments."""

    DEVELOPMENT = "development"
    TEST = "test"
    PRODUCTION = "production"


class LogLevel(StrEnum):
    """Supported application log levels."""

    DEBUG = "DEBUG"
    INFO = "INFO"
    WARNING = "WARNING"
    ERROR = "ERROR"
    CRITICAL = "CRITICAL"


class StorageBackend(StrEnum):
    MEMORY = "memory"
    SQLITE = "sqlite"


class Settings(BaseSettings):
    """Application-level settings.

    Exercise thresholds and model settings intentionally do not belong here;
    they will receive separate validated configuration contracts.
    """

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        env_prefix="FITNESS_COACH_",
        extra="ignore",
    )

    environment: Environment = Environment.DEVELOPMENT
    log_level: LogLevel = LogLevel.INFO
    log_json: bool = False
    service_name: str = Field(default="fitness-coach", min_length=1)
    exercise_config_directory: Path = DEFAULT_EXERCISE_CONFIG_DIRECTORY
    exercise_content_directory: Path = DEFAULT_EXERCISE_CONTENT_DIRECTORY
    session_rest_after_ms: int = Field(default=30_000, ge=1)
    api_host: str = Field(default="127.0.0.1", min_length=1)
    api_port: int = Field(default=8000, ge=1, le=65_535)
    api_allowed_hosts: str = "127.0.0.1,localhost,testserver"
    api_max_request_bytes: int = Field(default=1_000_000, ge=1024)
    api_slow_request_ms: float = Field(default=500.0, gt=0)
    api_graceful_shutdown_seconds: int = Field(default=10, ge=1)
    storage_backend: StorageBackend = StorageBackend.MEMORY
    session_database_path: Path = Path("artifacts/runtime/sessions.sqlite3")
    pose_database_path: Path = Path("artifacts/runtime/pose.sqlite3")
    control_database_path: Path = Path("artifacts/runtime/control.sqlite3")
    node_id: str = Field(default_factory=socket.gethostname, min_length=1)
    session_lease_ttl_seconds: float = Field(default=30.0, gt=1)
    auth_enabled: bool = False
    auth_credentials_json: SecretStr = SecretStr("[]")
    security_https_only: bool = False
    drift_reference_json: str = "{}"

    @model_validator(mode="after")
    def validate_production_controls(self) -> "Settings":
        if self.environment is Environment.PRODUCTION:
            if self.storage_backend is not StorageBackend.SQLITE:
                raise ValueError("production requires durable storage")
            if not self.auth_enabled:
                raise ValueError("production requires authentication")
        if self.auth_enabled and not self.auth_credentials:
            raise ValueError("enabled authentication requires credentials")
        _ = self.drift_reference
        return self

    @property
    def allowed_hosts(self) -> tuple[str, ...]:
        """Return normalized trusted hosts from the environment-safe string."""

        hosts = tuple(
            item.strip() for item in self.api_allowed_hosts.split(",") if item.strip()
        )
        if not hosts:
            raise ValueError("api_allowed_hosts must include at least one host")
        return hosts

    @property
    def auth_credentials(self) -> tuple[dict[str, Any], ...]:
        """Parse credentials supplied through a secret deployment setting."""

        try:
            value = json.loads(self.auth_credentials_json.get_secret_value())
        except json.JSONDecodeError as error:
            raise ValueError("auth_credentials_json must be valid JSON") from error
        if not isinstance(value, list) or any(
            not isinstance(item, dict) for item in value
        ):
            raise ValueError("auth_credentials_json must contain a list of objects")
        return tuple(value)

    @property
    def drift_reference(self) -> dict[str, Any] | None:
        try:
            value = json.loads(self.drift_reference_json)
        except json.JSONDecodeError as error:
            raise ValueError("drift_reference_json must be valid JSON") from error
        if value == {}:
            return None
        if not isinstance(value, dict):
            raise ValueError("drift_reference_json must contain an object")
        return value
