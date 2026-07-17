"""Public request and response contracts for API v1."""

from datetime import datetime
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, EmailStr, Field


class RegisterRequest(BaseModel):
    """Payload for creating a new account."""

    email: EmailStr
    password: str = Field(min_length=12, max_length=128)
    full_name: str = Field(min_length=1, max_length=200)


class LoginRequest(BaseModel):
    """Payload for exchanging credentials for an access token."""

    email: EmailStr
    password: str = Field(min_length=1, max_length=128)


class UserResponse(BaseModel):
    """Public account representation; never includes credential material."""

    model_config = ConfigDict(from_attributes=True)

    id: UUID
    email: EmailStr
    full_name: str
    is_active: bool
    created_at: datetime


class TokenResponse(BaseModel):
    """Bearer token issued after successful authentication."""

    access_token: str
    token_type: str = "bearer"  # noqa: S105 - public scheme name, not a secret
    expires_in: int


class OrganizationCreateRequest(BaseModel):
    """Payload for creating a tenant organization."""

    name: str = Field(min_length=1, max_length=200)


class OrganizationResponse(BaseModel):
    """Public organization representation with the caller's role."""

    id: UUID
    name: str
    role: str
    created_at: datetime


class MemberAddRequest(BaseModel):
    """Payload for granting an existing account a role in the tenant."""

    email: EmailStr
    role: Literal["member", "admin"] = "member"


class MemberResponse(BaseModel):
    """One tenant member with their account identity and role."""

    user_id: UUID
    email: EmailStr
    full_name: str
    role: str
    joined_at: datetime


class ProjectCreateRequest(BaseModel):
    """Payload for creating a project inside an organization."""

    name: str = Field(min_length=1, max_length=200)
    description: str = Field(default="", max_length=2000)


class ProjectUpdateRequest(BaseModel):
    """Partial update; omitted fields keep their current values."""

    name: str | None = Field(default=None, min_length=1, max_length=200)
    description: str | None = Field(default=None, max_length=2000)


class ProjectResponse(BaseModel):
    """Public project representation."""

    model_config = ConfigDict(from_attributes=True)

    id: UUID
    organization_id: UUID
    name: str
    description: str
    created_at: datetime
    updated_at: datetime
