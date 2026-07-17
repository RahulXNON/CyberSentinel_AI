"""Version 1 tenant routes: organizations and their projects."""

from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, status

from cybersentinel_api.application.organizations.service import OrganizationService
from cybersentinel_api.application.projects.service import ProjectService
from cybersentinel_api.infrastructure.db.models import UserModel
from cybersentinel_api.presentation.api.dependencies import (
    get_current_user,
    get_organization_service,
    get_project_service,
)
from cybersentinel_api.presentation.api.v1.schemas import (
    MemberAddRequest,
    MemberResponse,
    OrganizationCreateRequest,
    OrganizationResponse,
    ProjectCreateRequest,
    ProjectResponse,
    ProjectUpdateRequest,
)

router = APIRouter(prefix="/organizations", tags=["organizations"])

CurrentUser = Annotated[UserModel, Depends(get_current_user)]
Organizations = Annotated[OrganizationService, Depends(get_organization_service)]
Projects = Annotated[ProjectService, Depends(get_project_service)]


@router.post(
    "",
    status_code=status.HTTP_201_CREATED,
    summary="Create an organization",
)
async def create_organization(
    payload: OrganizationCreateRequest,
    user: CurrentUser,
    organizations: Organizations,
) -> OrganizationResponse:
    """Create a tenant; the caller becomes its owner."""
    organization, role = await organizations.create(user.id, payload.name)
    return OrganizationResponse(
        id=organization.id,
        name=organization.name,
        role=role,
        created_at=organization.created_at,
    )


@router.get("", summary="List the caller's organizations")
async def list_organizations(
    user: CurrentUser,
    organizations: Organizations,
) -> list[OrganizationResponse]:
    """List every organization the caller belongs to."""
    return [
        OrganizationResponse(
            id=organization.id,
            name=organization.name,
            role=role,
            created_at=organization.created_at,
        )
        for organization, role in await organizations.list_for_user(user.id)
    ]


@router.get("/{organization_id}", summary="Fetch one organization")
async def get_organization(
    organization_id: UUID,
    user: CurrentUser,
    organizations: Organizations,
) -> OrganizationResponse:
    """Fetch an organization the caller belongs to; others see 404."""
    organization, role = await organizations.get_for_member(user.id, organization_id)
    return OrganizationResponse(
        id=organization.id,
        name=organization.name,
        role=role,
        created_at=organization.created_at,
    )


@router.get("/{organization_id}/members", summary="List members")
async def list_members(
    organization_id: UUID,
    user: CurrentUser,
    organizations: Organizations,
) -> list[MemberResponse]:
    """List the tenant roster; any member may read."""
    return [
        MemberResponse(
            user_id=account.id,
            email=account.email,
            full_name=account.full_name,
            role=membership.role,
            joined_at=membership.created_at,
        )
        for membership, account in await organizations.list_members(
            user.id, organization_id
        )
    ]


@router.post(
    "/{organization_id}/members",
    status_code=status.HTTP_201_CREATED,
    summary="Add a member",
)
async def add_member(
    organization_id: UUID,
    payload: MemberAddRequest,
    user: CurrentUser,
    organizations: Organizations,
) -> MemberResponse:
    """Grant a registered account a role; only owners may grant admin."""
    membership, account = await organizations.add_member(
        user.id, organization_id, payload.email, payload.role
    )
    return MemberResponse(
        user_id=account.id,
        email=account.email,
        full_name=account.full_name,
        role=membership.role,
        joined_at=membership.created_at,
    )


@router.delete(
    "/{organization_id}/members/{user_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Remove a member",
)
async def remove_member(
    organization_id: UUID,
    user_id: UUID,
    user: CurrentUser,
    organizations: Organizations,
) -> None:
    """Revoke a membership; the owner can never be removed."""
    await organizations.remove_member(user.id, organization_id, user_id)


@router.post(
    "/{organization_id}/projects",
    status_code=status.HTTP_201_CREATED,
    summary="Create a project",
)
async def create_project(
    organization_id: UUID,
    payload: ProjectCreateRequest,
    user: CurrentUser,
    projects: Projects,
) -> ProjectResponse:
    """Create a project inside the tenant; requires owner or admin."""
    project = await projects.create(
        user.id, organization_id, payload.name, payload.description
    )
    return ProjectResponse.model_validate(project)


@router.get("/{organization_id}/projects", summary="List projects")
async def list_projects(
    organization_id: UUID,
    user: CurrentUser,
    projects: Projects,
) -> list[ProjectResponse]:
    """List the tenant's projects; any member may read."""
    return [
        ProjectResponse.model_validate(project)
        for project in await projects.list_for_organization(user.id, organization_id)
    ]


@router.get(
    "/{organization_id}/projects/{project_id}",
    summary="Fetch one project",
)
async def get_project(
    organization_id: UUID,
    project_id: UUID,
    user: CurrentUser,
    projects: Projects,
) -> ProjectResponse:
    """Fetch one tenant project; any member may read."""
    project = await projects.get(user.id, organization_id, project_id)
    return ProjectResponse.model_validate(project)


@router.patch(
    "/{organization_id}/projects/{project_id}",
    summary="Update a project",
)
async def update_project(
    organization_id: UUID,
    project_id: UUID,
    payload: ProjectUpdateRequest,
    user: CurrentUser,
    projects: Projects,
) -> ProjectResponse:
    """Partially update a project; requires owner or admin."""
    project = await projects.update(
        user.id,
        organization_id,
        project_id,
        name=payload.name,
        description=payload.description,
    )
    return ProjectResponse.model_validate(project)


@router.delete(
    "/{organization_id}/projects/{project_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Delete a project",
)
async def delete_project(
    organization_id: UUID,
    project_id: UUID,
    user: CurrentUser,
    projects: Projects,
) -> None:
    """Remove a project; requires owner or admin."""
    await projects.delete(user.id, organization_id, project_id)
