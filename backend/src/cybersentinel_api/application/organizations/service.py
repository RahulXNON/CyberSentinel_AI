"""Organization business rules: creation, membership, and tenant checks."""

from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncSession

from cybersentinel_api.errors import (
    AlreadyExistsError,
    NotFoundError,
    PermissionDeniedError,
)
from cybersentinel_api.infrastructure.db.models import (
    OrganizationMembershipModel,
    OrganizationModel,
    UserModel,
)
from cybersentinel_api.infrastructure.db.repositories.organizations import (
    OrganizationRepository,
)
from cybersentinel_api.infrastructure.db.repositories.users import UserRepository

ROLE_OWNER = "owner"
ROLE_ADMIN = "admin"
ROLE_MEMBER = "member"
WRITE_ROLES = frozenset({ROLE_OWNER, ROLE_ADMIN})


class OrganizationService:
    """Enforce the tenant boundary for every organization-scoped operation."""

    def __init__(self, session: AsyncSession) -> None:
        self._session = session
        self._organizations = OrganizationRepository(session)

    async def create(self, user_id: UUID, name: str) -> tuple[OrganizationModel, str]:
        """Create an organization; the creator becomes its owner."""
        organization = OrganizationModel(name=name.strip())
        await self._organizations.add(organization)
        membership = OrganizationMembershipModel(
            organization_id=organization.id,
            user_id=user_id,
            role=ROLE_OWNER,
        )
        await self._organizations.add_membership(membership)
        await self._session.commit()
        return organization, ROLE_OWNER

    async def list_for_user(self, user_id: UUID) -> list[tuple[OrganizationModel, str]]:
        """List the caller's organizations with their role in each."""
        rows = await self._organizations.list_for_user(user_id)
        return [(organization, membership.role) for organization, membership in rows]

    async def get_for_member(
        self, user_id: UUID, organization_id: UUID
    ) -> tuple[OrganizationModel, str]:
        """Fetch one organization the caller belongs to, or report absence."""
        membership = await self.require_membership(user_id, organization_id)
        organization = await self._organizations.get_by_id(organization_id)
        if organization is None:
            raise NotFoundError
        return organization, membership.role

    async def require_membership(
        self, user_id: UUID, organization_id: UUID
    ) -> OrganizationMembershipModel:
        """Verify tenant access; absence and denial are indistinguishable."""
        membership = await self._organizations.get_membership(organization_id, user_id)
        if membership is None:
            raise NotFoundError
        return membership

    async def require_write_membership(
        self, user_id: UUID, organization_id: UUID
    ) -> OrganizationMembershipModel:
        """Verify the caller may modify tenant resources."""
        membership = await self.require_membership(user_id, organization_id)
        if membership.role not in WRITE_ROLES:
            raise PermissionDeniedError
        return membership

    async def list_members(
        self, user_id: UUID, organization_id: UUID
    ) -> list[tuple[OrganizationMembershipModel, UserModel]]:
        """List tenant members; any member may read the roster."""
        await self.require_membership(user_id, organization_id)
        return await self._organizations.list_members(organization_id)

    async def add_member(
        self, caller_id: UUID, organization_id: UUID, email: str, role: str
    ) -> tuple[OrganizationMembershipModel, UserModel]:
        """Grant an existing account a role; only owners may mint admins."""
        caller = await self.require_write_membership(caller_id, organization_id)
        if role == ROLE_ADMIN and caller.role != ROLE_OWNER:
            raise PermissionDeniedError
        user = await UserRepository(self._session).get_by_email(email.strip().lower())
        if user is None or not user.is_active:
            raise NotFoundError
        existing = await self._organizations.get_membership(organization_id, user.id)
        if existing is not None:
            raise AlreadyExistsError
        membership = OrganizationMembershipModel(
            organization_id=organization_id,
            user_id=user.id,
            role=role,
        )
        await self._organizations.add_membership(membership)
        await self._session.commit()
        return membership, user

    async def remove_member(
        self, caller_id: UUID, organization_id: UUID, target_user_id: UUID
    ) -> None:
        """Revoke a membership.

        The owner can never be removed. Anyone may leave; removing someone
        else needs a write role, and removing an admin needs the owner.
        """
        caller = await self.require_membership(caller_id, organization_id)
        target = await self._organizations.get_membership(
            organization_id, target_user_id
        )
        if target is None:
            raise NotFoundError
        if target.role == ROLE_OWNER:
            raise PermissionDeniedError
        if caller.user_id != target.user_id:
            if caller.role not in WRITE_ROLES:
                raise PermissionDeniedError
            if target.role == ROLE_ADMIN and caller.role != ROLE_OWNER:
                raise PermissionDeniedError
        await self._organizations.delete_membership(target)
        await self._session.commit()
