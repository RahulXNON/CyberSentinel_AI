"""Persistence operations for user accounts."""

from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from cybersentinel_api.infrastructure.db.models import UserModel


class UserRepository:
    """Own every SQL statement that touches the users table."""

    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def get_by_email(self, email: str) -> UserModel | None:
        """Fetch one user by normalized email address."""
        result = await self._session.execute(
            select(UserModel).where(UserModel.email == email)
        )
        return result.scalar_one_or_none()

    async def get_by_id(self, user_id: UUID) -> UserModel | None:
        """Fetch one user by primary key."""
        return await self._session.get(UserModel, user_id)

    async def add(self, user: UserModel) -> None:
        """Stage a new user and surface constraint violations early."""
        self._session.add(user)
        await self._session.flush()
