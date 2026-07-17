"""Version 1 system-health routes."""

from typing import Annotated

from fastapi import APIRouter, Depends
from sqlalchemy.exc import SQLAlchemyError

from cybersentinel_api.database import Database
from cybersentinel_api.errors import DatabaseUnavailableError
from cybersentinel_api.presentation.api.dependencies import get_database
from cybersentinel_api.presentation.api.v1.auth import router as auth_router
from cybersentinel_api.presentation.api.v1.organizations import (
    router as organizations_router,
)

router = APIRouter()
router.include_router(auth_router)
router.include_router(organizations_router)


@router.get("/health", summary="Liveness check", tags=["system"])
async def healthcheck() -> dict[str, str]:
    """Confirm that the API process is running without exposing dependencies."""
    return {"status": "ok"}


@router.get("/health/ready", summary="Readiness check", tags=["system"])
async def readiness_check(
    database: Annotated[Database, Depends(get_database)],
) -> dict[str, str]:
    """Confirm that the API can communicate with PostgreSQL."""
    try:
        await database.ping()
    except (SQLAlchemyError, OSError) as exc:
        raise DatabaseUnavailableError from exc
    return {"status": "ready"}
