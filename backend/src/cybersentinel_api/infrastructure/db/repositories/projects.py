"""Persistence operations for projects, always scoped to one organization."""

from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from cybersentinel_api.infrastructure.db.models import ProjectModel


class ProjectRepository:
    """Own every SQL statement that touches the projects table.

    Every read filters by organization_id first so a record can never leak
    across the tenant boundary, even when the project id is known.
    """

    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def add(self, project: ProjectModel) -> None:
        """Stage a new project."""
        self._session.add(project)
        await self._session.flush()

    async def get_for_organization(
        self, organization_id: UUID, project_id: UUID
    ) -> ProjectModel | None:
        """Fetch one project only if it belongs to the given organization."""
        result = await self._session.execute(
            select(ProjectModel).where(
                ProjectModel.organization_id == organization_id,
                ProjectModel.id == project_id,
            )
        )
        return result.scalar_one_or_none()

    async def list_for_organization(self, organization_id: UUID) -> list[ProjectModel]:
        """List every project inside one organization."""
        result = await self._session.execute(
            select(ProjectModel)
            .where(ProjectModel.organization_id == organization_id)
            .order_by(ProjectModel.created_at)
        )
        return list(result.scalars().all())

    async def delete(self, project: ProjectModel) -> None:
        """Stage removal of one project."""
        await self._session.delete(project)
        await self._session.flush()
