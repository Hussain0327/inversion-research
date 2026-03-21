"""EBITDA bridge scenario endpoints."""

from datetime import UTC, datetime
from uuid import UUID

import sqlalchemy as sa
from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, Query, Request
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from src.api.deps import get_current_user, get_db
from src.api.pagination import load_cursor_or_400
from src.api.rate_limit import limiter
from src.api.schemas.bridge import BridgeReviewCreate, BridgeRunRequest, BridgeScenarioResponse
from src.api.schemas.common import PaginatedResponse
from src.api.schemas.job import JobResponse
from src.models.bridge import BridgeScenario
from src.models.company import Company
from src.models.enums import JobStatus, JobType
from src.models.job import Job
from src.models.user import User

router = APIRouter(prefix="/api/v1", tags=["bridge"])


@router.post("/companies/{company_id}/bridge", response_model=JobResponse, status_code=201)
@limiter.limit("10/minute")
async def run_bridge(
    request: Request,
    company_id: UUID,
    body: BridgeRunRequest,
    background_tasks: BackgroundTasks,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
) -> Job:
    """Queues an EBITDA bridge scenario computation via Celery.

    Args:
        request: The incoming HTTP request (used for rate limiting).
        company_id: UUID of the company.
        body: Bridge run parameters including scenario name and assumptions.
        background_tasks: FastAPI background task runner.
        db: Async database session.

    Returns:
        The created job record.

    Raises:
        HTTPException: If company not found.
    """
    company = await db.get(Company, company_id)
    if company is None or company.deleted_at is not None:
        raise HTTPException(status_code=404, detail="Company not found")

    job = Job(
        job_type=JobType.RUN_BRIDGE,
        target_id=company_id,
        status=JobStatus.QUEUED,
    )
    db.add(job)
    await db.flush()
    await db.refresh(job)

    from src.jobs.engine_tasks import run_bridge as run_bridge_task

    background_tasks.add_task(
        run_bridge_task.delay,
        str(job.id),
        str(company_id),
        body.scenario_name,
        body.assumptions,
    )

    return job


@router.get(
    "/companies/{company_id}/bridge/scenarios",
    response_model=PaginatedResponse[BridgeScenarioResponse],
)
async def list_scenarios(
    company_id: UUID,
    cursor: str | None = None,
    limit: int = Query(default=50, ge=1, le=200),
    db: AsyncSession = Depends(get_db),
) -> dict:
    """Lists bridge scenarios for a company with cursor-based pagination.

    Args:
        company_id: UUID of the company.
        cursor: Optional pagination cursor.
        limit: Maximum number of items to return.
        db: Async database session.

    Returns:
        Paginated response with scenario items, next cursor, and total count.
    """
    query = (
        select(BridgeScenario)
        .where(BridgeScenario.company_id == company_id)
        .order_by(BridgeScenario.computed_at.desc(), BridgeScenario.id.desc())
    )

    if cursor is not None:
        cursor_obj = await load_cursor_or_400(db, BridgeScenario, cursor)
        query = query.where(
            sa.tuple_(BridgeScenario.computed_at, BridgeScenario.id)
            < sa.tuple_(cursor_obj.computed_at, cursor_obj.id)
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
        .select_from(BridgeScenario)
        .where(BridgeScenario.company_id == company_id)
    )
    total = (await db.execute(count_query)).scalar()

    return {"items": items, "next_cursor": next_cursor, "total": total}


@router.post(
    "/bridge/{scenario_id}/review",
    response_model=BridgeScenarioResponse,
    summary="Review a bridge scenario",
)
async def review_bridge(
    scenario_id: UUID,
    body: BridgeReviewCreate,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
) -> BridgeScenario:
    """Submits a human review for a bridge scenario.

    Args:
        scenario_id: UUID of the bridge scenario.
        body: Review details including status and optional notes.
        db: Async database session.
        user: The authenticated reviewer.

    Returns:
        The updated bridge scenario.

    Raises:
        HTTPException: If scenario not found.
    """
    scenario = await db.get(BridgeScenario, scenario_id)
    if scenario is None:
        raise HTTPException(status_code=404, detail="Bridge scenario not found")

    scenario.review_status = body.review_status
    scenario.review_notes = body.review_notes
    scenario.reviewed_by = user.id
    scenario.reviewed_at = datetime.now(UTC)

    await db.flush()
    await db.refresh(scenario)
    return scenario
