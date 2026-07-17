"""Password hashing and JWT primitives for the identity domain."""

from datetime import UTC, datetime, timedelta
from uuid import UUID

import jwt
from pwdlib import PasswordHash

from cybersentinel_api.errors import AuthenticationError

_password_hash = PasswordHash.recommended()

# Verifying against a real hash for unknown accounts keeps login timing
# uniform, so responses do not reveal whether an email address exists.
_DUMMY_HASH = _password_hash.hash("timing-equalization-placeholder")


def hash_password(password: str) -> str:
    """Hash a password with the current recommended algorithm (Argon2id)."""
    return _password_hash.hash(password)


def verify_password(password: str, password_hash: str | None) -> bool:
    """Check a candidate password in constant-shape time."""
    return _password_hash.verify(password, password_hash or _DUMMY_HASH) and (
        password_hash is not None
    )


class TokenService:
    """Issue and verify short-lived access tokens."""

    def __init__(self, secret: str, algorithm: str, ttl_seconds: int) -> None:
        self._secret = secret
        self._algorithm = algorithm
        self._ttl_seconds = ttl_seconds

    @property
    def ttl_seconds(self) -> int:
        """Expose the lifetime so responses can report expires_in."""
        return self._ttl_seconds

    def issue_access_token(self, user_id: UUID) -> str:
        """Create a signed access token for one authenticated user."""
        now = datetime.now(UTC)
        claims = {
            "sub": str(user_id),
            "iat": now,
            "exp": now + timedelta(seconds=self._ttl_seconds),
            "type": "access",
        }
        return jwt.encode(claims, self._secret, algorithm=self._algorithm)

    def decode_subject(self, token: str) -> UUID:
        """Return the verified user id or raise AuthenticationError."""
        try:
            claims = jwt.decode(
                token,
                self._secret,
                algorithms=[self._algorithm],
                options={"require": ["exp", "iat", "sub"]},
            )
        except jwt.PyJWTError as exc:
            raise AuthenticationError from exc
        if claims.get("type") != "access":
            raise AuthenticationError
        try:
            return UUID(str(claims["sub"]))
        except ValueError as exc:
            raise AuthenticationError from exc
