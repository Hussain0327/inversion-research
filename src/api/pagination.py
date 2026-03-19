"""Cursor-based pagination utilities."""

from uuid import UUID

from fastapi import HTTPException
from sqlalchemy.ext.asyncio import AsyncSession


async def load_cursor_or_400(
    db: AsyncSession,
    model,
    cursor: str,
):
    """Loads a cursor object or raises HTTP 400.

    Args:
        db: Async database session.
        model: The SQLAlchemy model class to look up.
        cursor: UUID string for the cursor position.

    Returns:
        The model instance at the cursor position.

    Raises:
        HTTPException: If cursor format is invalid or cursor not found.
    """
    try:
        cursor_uuid = UUID(cursor)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail="Invalid cursor format") from exc

    cursor_obj = await db.get(model, cursor_uuid)
    if cursor_obj is None:
        raise HTTPException(status_code=400, detail="Cursor not found or expired")
    return cursor_obj
