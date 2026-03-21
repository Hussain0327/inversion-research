"""Screener ranking and scorecard endpoints."""

from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from src.api.deps import get_db
from src.api.schemas.scorecard import RankingEntry, ScorecardResponse
from src.models.company import Company
from src.models.scorecard import ScorecardRun

router = APIRouter(prefix="/api/v1", tags=["screener"])


@router.get("/screener/rankings", response_model=list[RankingEntry])
async def get_rankings(
    db: AsyncSession = Depends(get_db),
) -> list[dict]:
    """Returns ranked scorecards across all companies.

    Uses each company's most recent scorecard run, sorted by overall
    score descending.

    Args:
        db: Async database session.

    Returns:
        List of ranking entries with company name, score, and timestamp.
    """
    # Subquery: latest run per company
    from sqlalchemy import func

    latest_subq = (
        select(
            ScorecardRun.company_id,
            func.max(ScorecardRun.computed_at).label("max_computed"),
        )
        .group_by(ScorecardRun.company_id)
        .subquery()
    )

    query = (
        select(ScorecardRun, Company.name)
        .join(Company, ScorecardRun.company_id == Company.id)
        .join(
            latest_subq,
            (ScorecardRun.company_id == latest_subq.c.company_id)
            & (ScorecardRun.computed_at == latest_subq.c.max_computed),
        )
        .order_by(ScorecardRun.overall_score.desc())
    )

    result = await db.execute(query)
    rows = result.all()

    return [
        {
            "company_id": run.company_id,
            "company_name": name,
            "overall_score": run.overall_score,
            "computed_at": run.computed_at,
        }
        for run, name in rows
    ]


@router.get("/companies/{company_id}/scorecard", response_model=ScorecardResponse)
async def get_scorecard(
    company_id: UUID,
    db: AsyncSession = Depends(get_db),
) -> ScorecardRun:
    """Returns the latest detailed scorecard for a company.

    Includes per-criterion results with evidence links.

    Args:
        company_id: UUID of the company.
        db: Async database session.

    Returns:
        The most recent scorecard run with results.

    Raises:
        HTTPException: If no scorecard exists for the company.
    """
    company = await db.get(Company, company_id)
    if company is None or company.deleted_at is not None:
        raise HTTPException(status_code=404, detail="Company not found")

    query = (
        select(ScorecardRun)
        .where(ScorecardRun.company_id == company_id)
        .options(selectinload(ScorecardRun.results))
        .order_by(ScorecardRun.computed_at.desc())
        .limit(1)
    )
    result = await db.execute(query)
    run = result.scalar_one_or_none()

    if run is None:
        raise HTTPException(status_code=404, detail="No scorecard found for this company")

    return run
