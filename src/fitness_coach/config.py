"""Validated application configuration loaded from environment variables."""

from enum import StrEnum
from pathlib import Path

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict

DEFAULT_EXERCISE_CONFIG_DIRECTORY = (
    Path(__file__).resolve().parent / "resources" / "exercises"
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
    session_rest_after_ms: int = Field(default=30_000, ge=1)
    api_host: str = Field(default="127.0.0.1", min_length=1)
    api_port: int = Field(default=8000, ge=1, le=65_535)
    api_allowed_hosts: str = "127.0.0.1,localhost,testserver"
    api_max_request_bytes: int = Field(default=1_000_000, ge=1024)
    api_slow_request_ms: float = Field(default=500.0, gt=0)
    api_graceful_shutdown_seconds: int = Field(default=10, ge=1)

    @property
    def allowed_hosts(self) -> tuple[str, ...]:
        """Return normalized trusted hosts from the environment-safe string."""

        hosts = tuple(
            item.strip() for item in self.api_allowed_hosts.split(",") if item.strip()
        )
        if not hosts:
            raise ValueError("api_allowed_hosts must include at least one host")
        return hosts
