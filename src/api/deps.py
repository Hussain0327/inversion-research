"""FastAPI dependency injection providers."""

from collections.abc import AsyncGenerator
from uuid import UUID

import jwt
from fastapi import Depends, HTTPException, Request
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.ext.asyncio import AsyncSession

from src.config import settings
from src.database import get_async_session
from src.models.user import User
from src.storage.base import BaseStorage

security = HTTPBearer()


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


async def get_current_user(
    credentials: HTTPAuthorizationCredentials = Depends(security),
    db: AsyncSession = Depends(get_db),
) -> User:
    """Extracts and validates a JWT token, returning the authenticated user.

    Args:
        credentials: Bearer token from the Authorization header.
        db: Async database session.

    Returns:
        The authenticated user record.

    Raises:
        HTTPException: If the token is invalid or the user is not found.
    """
    try:
        payload = jwt.decode(
            credentials.credentials,
            settings.JWT_SECRET_KEY,
            algorithms=[settings.JWT_ALGORITHM],
        )
        user_id = UUID(payload["sub"])
    except (jwt.PyJWTError, KeyError, ValueError):
        raise HTTPException(status_code=401, detail="Invalid token")

    user = await db.get(User, user_id)
    if user is None:
        raise HTTPException(status_code=401, detail="User not found")
    return user
