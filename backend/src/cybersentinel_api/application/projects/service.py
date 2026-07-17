"""Project business rules, always executed inside the tenant boundary."""

from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncSession

from cybersentinel_api.application.organizations.service import OrganizationService
from cybersentinel_api.errors import NotFoundError
from cybersentinel_api.infrastructure.db.models import ProjectModel
from cybersentinel_api.infrastructure.db.repositories.projects import (
    ProjectRepository,
)


class ProjectService:
    """CRUD for projects; membership is verified before any data access."""

    def __init__(self, session: AsyncSession) -> None:
        self._session = session
        self._projects = ProjectRepository(session)
        self._organizations = OrganizationService(session)

    async def create(
        self, user_id: UUID, organization_id: UUID, name: str, description: str
    ) -> ProjectModel:
        """Create a project; requires a write-capable role."""
        await self._organizations.require_write_membership(user_id, organization_id)
        project = ProjectModel(
            organization_id=organization_id,
            name=name.strip(),
            description=description.strip(),
        )
        await self._projects.add(project)
        await self._session.commit()
        return project

    async def list_for_organization(
        self, user_id: UUID, organization_id: UUID
    ) -> list[ProjectModel]:
        """List tenant projects; any member may read."""
        await self._organizations.require_membership(user_id, organization_id)
        return await self._projects.list_for_organization(organization_id)

    async def get(
        self, user_id: UUID, organization_id: UUID, project_id: UUID
    ) -> ProjectModel:
        """Fetch one tenant project; any member may read."""
        await self._organizations.require_membership(user_id, organization_id)
        project = await self._projects.get_for_organization(organization_id, project_id)
        if project is None:
            raise NotFoundError
        return project

    async def update(
        self,
        user_id: UUID,
        organization_id: UUID,
        project_id: UUID,
        *,
        name: str | None,
        description: str | None,
    ) -> ProjectModel:
        """Apply partial changes; requires a write-capable role."""
        await self._organizations.require_write_membership(user_id, organization_id)
        project = await self._projects.get_for_organization(organization_id, project_id)
        if project is None:
            raise NotFoundError
        if name is not None:
            project.name = name.strip()
        if description is not None:
            project.description = description.strip()
        await self._session.commit()
        # Reload the server-generated updated_at so serialization never
        # triggers lazy IO outside the request's async context.
        await self._session.refresh(project)
        return project

    async def delete(
        self, user_id: UUID, organization_id: UUID, project_id: UUID
    ) -> None:
        """Remove one tenant project; requires a write-capable role."""
        await self._organizations.require_write_membership(user_id, organization_id)
        project = await self._projects.get_for_organization(organization_id, project_id)
        if project is None:
            raise NotFoundError
        await self._projects.delete(project)
        await self._session.commit()
