"""FastAPI dependency providers for shared application resources."""

from collections.abc import AsyncIterator
from typing import Annotated

from fastapi import Depends, Request
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.ext.asyncio import AsyncSession

from cybersentinel_api.application.identity.security import TokenService
from cybersentinel_api.application.identity.service import AuthService
from cybersentinel_api.application.organizations.service import OrganizationService
from cybersentinel_api.application.projects.service import ProjectService
from cybersentinel_api.database import Database
from cybersentinel_api.errors import (
    AuthenticationError,
    ConfigurationError,
    DatabaseUnavailableError,
)
from cybersentinel_api.infrastructure.db.models import UserModel
from cybersentinel_api.settings import Settings

bearer_scheme = HTTPBearer(auto_error=False)


def get_application_settings(request: Request) -> Settings:
    """Inject the startup-validated settings instance into an endpoint."""
    return request.app.state.settings  # type: ignore[no-any-return]


async def get_database_session(request: Request) -> AsyncIterator[AsyncSession]:
    """Inject one database session or return a controlled service-unavailable error."""
    database: Database | None = getattr(request.app.state, "database", None)
    if database is None:
        raise DatabaseUnavailableError
    async for session in database.session():
        yield session


def get_database(request: Request) -> Database:
    """Inject database connectivity for lightweight operational endpoints."""
    database: Database | None = getattr(request.app.state, "database", None)
    if database is None:
        raise DatabaseUnavailableError
    return database


def get_token_service(
    settings: Annotated[Settings, Depends(get_application_settings)],
) -> TokenService:
    """Build the token service, failing loudly if signing is unconfigured."""
    if settings.jwt_secret_key is None:
        raise ConfigurationError("JWT_SECRET_KEY is not configured")
    return TokenService(
        secret=settings.jwt_secret_key.get_secret_value(),
        algorithm=settings.jwt_algorithm,
        ttl_seconds=settings.access_token_ttl_seconds,
    )


def get_auth_service(
    session: Annotated[AsyncSession, Depends(get_database_session)],
    tokens: Annotated[TokenService, Depends(get_token_service)],
) -> AuthService:
    """Assemble the identity service over one request-scoped session."""
    return AuthService(session, tokens)


def get_organization_service(
    session: Annotated[AsyncSession, Depends(get_database_session)],
) -> OrganizationService:
    """Assemble the organizations service over one request-scoped session."""
    return OrganizationService(session)


def get_project_service(
    session: Annotated[AsyncSession, Depends(get_database_session)],
) -> ProjectService:
    """Assemble the projects service over one request-scoped session."""
    return ProjectService(session)


async def get_current_user(
    credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(bearer_scheme)],
    auth: Annotated[AuthService, Depends(get_auth_service)],
    tokens: Annotated[TokenService, Depends(get_token_service)],
) -> UserModel:
    """Resolve the bearer token to an active account or return 401."""
    if credentials is None:
        raise AuthenticationError
    user_id = tokens.decode_subject(credentials.credentials)
    return await auth.get_active_user(user_id)
