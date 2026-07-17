"""Identity business rules: registration and credential verification."""

from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncSession

from cybersentinel_api.application.identity.security import (
    TokenService,
    hash_password,
    verify_password,
)
from cybersentinel_api.errors import AuthenticationError, EmailAlreadyRegisteredError
from cybersentinel_api.infrastructure.db.models import UserModel
from cybersentinel_api.infrastructure.db.repositories.users import UserRepository


class AuthService:
    """Coordinate identity rules across the repository and token service."""

    def __init__(self, session: AsyncSession, tokens: TokenService) -> None:
        self._session = session
        self._users = UserRepository(session)
        self._tokens = tokens

    @property
    def token_ttl_seconds(self) -> int:
        """Lifetime of issued access tokens, for expires_in reporting."""
        return self._tokens.ttl_seconds

    async def register(self, email: str, password: str, full_name: str) -> UserModel:
        """Create an account with a hashed password; emails are unique."""
        normalized_email = email.strip().lower()
        if await self._users.get_by_email(normalized_email) is not None:
            raise EmailAlreadyRegisteredError
        user = UserModel(
            email=normalized_email,
            password_hash=hash_password(password),
            full_name=full_name.strip(),
        )
        await self._users.add(user)
        await self._session.commit()
        return user

    async def login(self, email: str, password: str) -> str:
        """Verify credentials and issue an access token, or fail opaquely."""
        user = await self._users.get_by_email(email.strip().lower())
        password_valid = verify_password(
            password, user.password_hash if user is not None else None
        )
        if user is None or not password_valid or not user.is_active:
            raise AuthenticationError
        return self._tokens.issue_access_token(user.id)

    async def get_active_user(self, user_id: UUID) -> UserModel:
        """Resolve a token subject to an active account or fail."""
        user = await self._users.get_by_id(user_id)
        if user is None or not user.is_active:
            raise AuthenticationError
        return user
