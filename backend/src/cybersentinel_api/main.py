"""FastAPI application composition root and lifecycle management."""

import logging
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI

from cybersentinel_api.config import get_settings
from cybersentinel_api.database import Database
from cybersentinel_api.errors import register_exception_handlers
from cybersentinel_api.logging_config import configure_logging
from cybersentinel_api.presentation.api.dependencies import get_application_settings
from cybersentinel_api.presentation.api.v1.router import router as api_v1_router
from cybersentinel_api.presentation.middleware.request_id import RequestIdMiddleware
from cybersentinel_api.settings import Settings

logger = logging.getLogger(__name__)


def create_app(settings: Settings | None = None) -> FastAPI:
    """Create the HTTP application with injected configuration and lifecycle."""
    application_settings = settings or get_settings()

    @asynccontextmanager
    async def lifespan(app: FastAPI) -> AsyncIterator[None]:
        """Initialize and dispose resources that have application-wide lifetimes."""
        configure_logging(application_settings.log_level)
        app.state.settings = application_settings
        app.state.database = (
            Database(application_settings.database_url)
            if application_settings.database_url is not None
            else None
        )
        logger.info(
            "application_started",
            extra={"environment": application_settings.environment},
        )
        try:
            yield
        finally:
            database: Database | None = app.state.database
            if database is not None:
                await database.dispose()
            logger.info("application_stopped")

    app = FastAPI(
        title="CyberSentinel AI API",
        version="0.1.0",
        docs_url="/docs",
        redoc_url=None,
        lifespan=lifespan,
    )
    app.add_middleware(RequestIdMiddleware)
    app.dependency_overrides[get_application_settings] = lambda: application_settings
    register_exception_handlers(app)
    app.include_router(api_v1_router, prefix="/api/v1")
    return app


app = create_app()
