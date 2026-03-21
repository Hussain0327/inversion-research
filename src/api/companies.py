"""Company CRUD endpoints."""

from uuid import UUID

import sqlalchemy as sa
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from src.api.deps import get_current_user, get_db
from src.api.pagination import load_cursor_or_400
from src.api.schemas.common import PaginatedResponse
from src.api.schemas.company import CompanyCreate, CompanyResponse, CompanyUpdate
from src.models.company import Company
from src.models.user import User

router = APIRouter(prefix="/api/v1/companies", tags=["companies"])


@router.post("", response_model=CompanyResponse, status_code=201)
async def create_company(
    payload: CompanyCreate,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
) -> Company:
    """Creates a new company record.

    Args:
        payload: Company creation data.
        db: Async database session.

    Returns:
        The newly created company.
    """
    company = Company(**payload.model_dump())
    db.add(company)
    await db.flush()
    await db.refresh(company)
    return company


@router.get("", response_model=PaginatedResponse[CompanyResponse])
async def list_companies(
    cursor: str | None = None,
    limit: int = Query(default=50, ge=1, le=200),
    db: AsyncSession = Depends(get_db),
) -> dict:
    """Lists companies with cursor-based pagination.

    Args:
        cursor: Optional pagination cursor.
        limit: Maximum number of items to return.
        db: Async database session.

    Returns:
        Paginated response with company items, next cursor, and total count.
    """
    query = (
        select(Company)
        .where(Company.deleted_at.is_(None))
        .order_by(Company.created_at.desc(), Company.id.desc())
    )

    if cursor is not None:
        cursor_company = await load_cursor_or_400(db, Company, cursor)
        query = query.where(
            sa.tuple_(Company.created_at, Company.id)
            < sa.tuple_(cursor_company.created_at, cursor_company.id)
        )

    query = query.limit(limit + 1)
    result = await db.execute(query)
    companies = list(result.scalars().all())

    next_cursor = None
    if len(companies) > limit:
        companies = companies[:limit]
        next_cursor = str(companies[-1].id)

    count_query = select(func.count()).select_from(Company).where(Company.deleted_at.is_(None))
    total = (await db.execute(count_query)).scalar()

    return {"items": companies, "next_cursor": next_cursor, "total": total}


@router.get("/{company_id}", response_model=CompanyResponse)
async def get_company(
    company_id: UUID,
    db: AsyncSession = Depends(get_db),
) -> Company:
    """Retrieves a single company by ID.

    Args:
        company_id: UUID of the company.
        db: Async database session.

    Returns:
        The requested company.

    Raises:
        HTTPException: If company not found or soft-deleted.
    """
    company = await db.get(Company, company_id)
    if company is None or company.deleted_at is not None:
        raise HTTPException(status_code=404, detail="Company not found")
    return company


@router.patch("/{company_id}", response_model=CompanyResponse)
async def update_company(
    company_id: UUID,
    payload: CompanyUpdate,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
) -> Company:
    """Updates a company's fields.

    Args:
        company_id: UUID of the company.
        payload: Fields to update.
        db: Async database session.

    Returns:
        The updated company.

    Raises:
        HTTPException: If company not found or soft-deleted.
    """
    company = await db.get(Company, company_id)
    if company is None or company.deleted_at is not None:
        raise HTTPException(status_code=404, detail="Company not found")

    update_data = payload.model_dump(exclude_unset=True)
    for field, value in update_data.items():
        setattr(company, field, value)

    await db.flush()
    await db.refresh(company)
    return company
