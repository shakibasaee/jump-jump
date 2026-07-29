"""Central structured-logging configuration."""

import logging

import structlog

from fitness_coach.config import Settings


def configure_logging(settings: Settings) -> None:
    """Configure standard-library and structured logging once at startup."""

    logging.basicConfig(
        format="%(message)s",
        level=settings.log_level.value,
        force=True,
    )
    renderer = (
        structlog.processors.JSONRenderer()
        if settings.log_json
        else structlog.dev.ConsoleRenderer(colors=False)
    )
    structlog.configure(
        processors=[
            structlog.contextvars.merge_contextvars,
            structlog.processors.add_log_level,
            structlog.processors.TimeStamper(fmt="iso", utc=True),
            renderer,
        ],
        wrapper_class=structlog.make_filtering_bound_logger(
            logging.getLevelName(settings.log_level.value)
        ),
        logger_factory=structlog.PrintLoggerFactory(),
        cache_logger_on_first_use=True,
    )

