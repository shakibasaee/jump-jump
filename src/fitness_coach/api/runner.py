"""Production ASGI server entry point."""

import uvicorn

from fitness_coach.api.app import create_app
from fitness_coach.application import build_application
from fitness_coach.config import Settings
from fitness_coach.logging import configure_logging


def main() -> None:
    """Build dependencies once and serve the HTTP application."""

    settings = Settings()
    configure_logging(settings)
    uvicorn.run(
        create_app(build_application(settings)),
        host=settings.api_host,
        port=settings.api_port,
        timeout_graceful_shutdown=settings.api_graceful_shutdown_seconds,
    )
