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
    async for session in get_async_session():
        yield session


async def get_storage(request: Request) -> BaseStorage:
    return request.app.state.storage


async def get_current_user(db: AsyncSession = Depends(get_db)) -> User:
    """Returns a hardcoded dev user. Replace with JWT auth later."""
    result = await db.execute(select(User).where(User.id == DEV_USER_ID))
    user = result.scalar_one_or_none()
    if user is None:
        # Auto-create dev user on first request
        user = User(id=DEV_USER_ID, email=DEV_USER_EMAIL)
        db.add(user)
        await db.flush()
    return user
