"""Persistence operations for organizations and memberships."""

from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from cybersentinel_api.infrastructure.db.models import (
    OrganizationMembershipModel,
    OrganizationModel,
    UserModel,
)


class OrganizationRepository:
    """Own every SQL statement that touches organizations and memberships."""

    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def add(self, organization: OrganizationModel) -> None:
        """Stage a new organization."""
        self._session.add(organization)
        await self._session.flush()

    async def add_membership(self, membership: OrganizationMembershipModel) -> None:
        """Stage a new membership grant."""
        self._session.add(membership)
        await self._session.flush()

    async def get_membership(
        self, organization_id: UUID, user_id: UUID
    ) -> OrganizationMembershipModel | None:
        """Fetch the caller's membership; None means no tenant access."""
        result = await self._session.execute(
            select(OrganizationMembershipModel).where(
                OrganizationMembershipModel.organization_id == organization_id,
                OrganizationMembershipModel.user_id == user_id,
            )
        )
        return result.scalar_one_or_none()

    async def get_by_id(self, organization_id: UUID) -> OrganizationModel | None:
        """Fetch one organization by primary key."""
        return await self._session.get(OrganizationModel, organization_id)

    async def list_members(
        self, organization_id: UUID
    ) -> list[tuple[OrganizationMembershipModel, UserModel]]:
        """List every membership in one organization with its account."""
        result = await self._session.execute(
            select(OrganizationMembershipModel, UserModel)
            .join(UserModel, UserModel.id == OrganizationMembershipModel.user_id)
            .where(OrganizationMembershipModel.organization_id == organization_id)
            .order_by(OrganizationMembershipModel.created_at)
        )
        return [(row[0], row[1]) for row in result.all()]

    async def delete_membership(self, membership: OrganizationMembershipModel) -> None:
        """Stage removal of one membership grant."""
        await self._session.delete(membership)
        await self._session.flush()

    async def list_for_user(
        self, user_id: UUID
    ) -> list[tuple[OrganizationModel, OrganizationMembershipModel]]:
        """List every organization the user belongs to, with their role."""
        result = await self._session.execute(
            select(OrganizationModel, OrganizationMembershipModel)
            .join(
                OrganizationMembershipModel,
                OrganizationMembershipModel.organization_id == OrganizationModel.id,
            )
            .where(OrganizationMembershipModel.user_id == user_id)
            .order_by(OrganizationModel.created_at)
        )
        return [(row[0], row[1]) for row in result.all()]
