"""Version 1 identity routes: register, login, current user."""

from typing import Annotated

from fastapi import APIRouter, Depends, status

from cybersentinel_api.application.identity.service import AuthService
from cybersentinel_api.infrastructure.db.models import UserModel
from cybersentinel_api.presentation.api.dependencies import (
    get_auth_service,
    get_current_user,
)
from cybersentinel_api.presentation.api.v1.schemas import (
    LoginRequest,
    RegisterRequest,
    TokenResponse,
    UserResponse,
)

router = APIRouter(prefix="/auth", tags=["auth"])


@router.post(
    "/register",
    status_code=status.HTTP_201_CREATED,
    summary="Create an account",
)
async def register(
    payload: RegisterRequest,
    auth: Annotated[AuthService, Depends(get_auth_service)],
) -> UserResponse:
    """Register a new user and return its public representation."""
    user = await auth.register(
        email=payload.email,
        password=payload.password,
        full_name=payload.full_name,
    )
    return UserResponse.model_validate(user)


@router.post("/login", summary="Exchange credentials for an access token")
async def login(
    payload: LoginRequest,
    auth: Annotated[AuthService, Depends(get_auth_service)],
) -> TokenResponse:
    """Authenticate and issue a short-lived bearer token."""
    token = await auth.login(email=payload.email, password=payload.password)
    return TokenResponse(
        access_token=token,
        expires_in=auth.token_ttl_seconds,
    )


@router.get("/me", summary="Return the authenticated account")
async def read_current_user(
    user: Annotated[UserModel, Depends(get_current_user)],
) -> UserResponse:
    """Identify the caller from a valid bearer token."""
    return UserResponse.model_validate(user)
