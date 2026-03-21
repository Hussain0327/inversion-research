"""Contradiction listing and review endpoints."""

from datetime import UTC, datetime
from uuid import UUID

import sqlalchemy as sa
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from src.api.deps import get_current_user, get_db
from src.api.pagination import load_cursor_or_400
from src.api.schemas.common import PaginatedResponse
from src.api.schemas.contradiction import ContradictionResponse, ContradictionReviewCreate
from src.models.company import Company
from src.models.contradiction import Contradiction
from src.models.enums import ContradictionReviewStatus, ContradictionSeverity
from src.models.user import User

router = APIRouter(prefix="/api/v1", tags=["contradictions"])


@router.get(
    "/companies/{company_id}/contradictions",
    response_model=PaginatedResponse[ContradictionResponse],
)
async def list_contradictions(
    company_id: UUID,
    severity: ContradictionSeverity | None = None,
    review_status: ContradictionReviewStatus | None = None,
    cursor: str | None = None,
    limit: int = Query(default=50, ge=1, le=200),
    db: AsyncSession = Depends(get_db),
) -> dict:
    """Lists contradictions for a company with optional filters.

    Args:
        company_id: UUID of the company.
        severity: Optional severity filter.
        review_status: Optional review status filter.
        cursor: Optional pagination cursor.
        limit: Maximum number of items to return.
        db: Async database session.

    Returns:
        Paginated response with contradiction items, next cursor, and total count.
    """
    company = await db.get(Company, company_id)
    if company is None or company.deleted_at is not None:
        raise HTTPException(status_code=404, detail="Company not found")

    query = (
        select(Contradiction)
        .where(Contradiction.company_id == company_id)
        .order_by(Contradiction.detected_at.desc(), Contradiction.id.desc())
    )

    if severity is not None:
        query = query.where(Contradiction.severity == severity)
    if review_status is not None:
        query = query.where(Contradiction.review_status == review_status)

    if cursor is not None:
        cursor_obj = await load_cursor_or_400(db, Contradiction, cursor)
        query = query.where(
            sa.tuple_(Contradiction.detected_at, Contradiction.id)
            < sa.tuple_(cursor_obj.detected_at, cursor_obj.id)
        )

    query = query.limit(limit + 1)
    result = await db.execute(query)
    items = list(result.scalars().all())

    next_cursor = None
    if len(items) > limit:
        items = items[:limit]
        next_cursor = str(items[-1].id)

    count_query = (
        select(func.count())
        .select_from(Contradiction)
        .where(Contradiction.company_id == company_id)
    )
    if severity is not None:
        count_query = count_query.where(Contradiction.severity == severity)
    if review_status is not None:
        count_query = count_query.where(Contradiction.review_status == review_status)
    total = (await db.execute(count_query)).scalar()

    return {"items": items, "next_cursor": next_cursor, "total": total}


@router.post(
    "/contradictions/{contradiction_id}/review",
    response_model=ContradictionResponse,
    summary="Review a contradiction",
)
async def review_contradiction(
    contradiction_id: UUID,
    body: ContradictionReviewCreate,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
) -> Contradiction:
    """Submits a human review for a contradiction.

    Args:
        contradiction_id: UUID of the contradiction.
        body: Review details including status and optional notes.
        db: Async database session.
        user: The authenticated reviewer.

    Returns:
        The updated contradiction record.

    Raises:
        HTTPException: If contradiction not found.
    """
    contradiction = await db.get(Contradiction, contradiction_id)
    if contradiction is None:
        raise HTTPException(status_code=404, detail="Contradiction not found")

    contradiction.review_status = body.review_status
    contradiction.review_notes = body.review_notes
    contradiction.reviewed_by = user.id
    contradiction.reviewed_at = datetime.now(UTC)

    await db.flush()
    await db.refresh(contradiction)
    return contradiction
