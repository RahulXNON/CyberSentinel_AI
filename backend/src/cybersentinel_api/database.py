"""Async PostgreSQL connectivity and request-scoped sessions."""

from collections.abc import AsyncIterator

from sqlalchemy import text
from sqlalchemy.ext.asyncio import (
    AsyncEngine,
    AsyncSession,
    async_sessionmaker,
    create_async_engine,
)


class Database:
    """Own the engine pool and create short-lived sessions for requests."""

    def __init__(self, database_url: str) -> None:
        """Build a pool that validates stale connections before reuse."""
        self._engine: AsyncEngine = create_async_engine(
            database_url,
            pool_pre_ping=True,
            pool_size=5,
            max_overflow=10,
        )
        self._session_factory = async_sessionmaker(
            bind=self._engine,
            class_=AsyncSession,
            expire_on_commit=False,
        )

    async def session(self) -> AsyncIterator[AsyncSession]:
        """Yield one session and always close it when request work finishes."""
        async with self._session_factory() as session:
            yield session

    async def ping(self) -> None:
        """Verify that PostgreSQL accepts a minimal query."""
        async with self._engine.connect() as connection:
            await connection.execute(text("SELECT 1"))

    async def dispose(self) -> None:
        """Close pooled connections during graceful application shutdown."""
        await self._engine.dispose()
