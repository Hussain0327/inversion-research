"""FastAPI dependency injection providers."""

import uuid
from collections.abc import AsyncGenerator

from fastapi import Depends, Request
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from src.database import get_async_session
from src.models.user import User
from src.storage.base import BaseStorage

# Hardcoded dev user ID — replaced with real auth later
DEV_USER_ID = uuid.UUID("00000000-0000-0000-0000-000000000001")
DEV_USER_EMAIL = "dev@inversion.capital"


async def get_db() -> AsyncGenerator[AsyncSession, None]:
    """Yields an async database session.

    Yields:
        An async SQLAlchemy session that auto-commits on success.
    """
    async for session in get_async_session():
        yield session


async def get_storage(request: Request) -> BaseStorage:
    """Returns the application storage backend.

    Args:
        request: The incoming HTTP request.

    Returns:
        The configured storage backend instance.
    """
    return request.app.state.storage


async def get_current_user(db: AsyncSession = Depends(get_db)) -> User:
    """Returns a hardcoded dev user for local development.

    Auto-creates the dev user on first request. Replace with
    JWT-based authentication before production deployment.

    Args:
        db: Async database session.

    Returns:
        The authenticated user record.
    """
    result = await db.execute(select(User).where(User.id == DEV_USER_ID))
    user = result.scalar_one_or_none()
    if user is None:
        # Auto-create dev user on first request
        user = User(id=DEV_USER_ID, email=DEV_USER_EMAIL)
        db.add(user)
        await db.flush()
    return user
