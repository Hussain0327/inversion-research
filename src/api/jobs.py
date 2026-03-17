from uuid import UUID

import sqlalchemy as sa
from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, Query
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from src.api.deps import get_db
from src.api.pagination import load_cursor_or_400
from src.api.schemas.common import PaginatedResponse
from src.api.schemas.job import JobResponse
from src.models.enums import JobStatus, JobType
from src.models.job import Job

router = APIRouter(prefix="/api/v1/jobs", tags=["jobs"])

MAX_RETRIES = 3


@router.get("", response_model=PaginatedResponse[JobResponse])
async def list_jobs(
    job_type: JobType | None = None,
    status: JobStatus | None = None,
    cursor: str | None = None,
    limit: int = Query(default=50, ge=1, le=200),
    db: AsyncSession = Depends(get_db),
) -> dict:
    query = select(Job).order_by(Job.queued_at.desc(), Job.id.desc())

    if job_type is not None:
        query = query.where(Job.job_type == job_type)
    if status is not None:
        query = query.where(Job.status == status)

    if cursor is not None:
        cursor_job = await load_cursor_or_400(db, Job, cursor)
        query = query.where(
            sa.tuple_(Job.queued_at, Job.id)
            < sa.tuple_(cursor_job.queued_at, cursor_job.id)
        )

    query = query.limit(limit + 1)
    result = await db.execute(query)
    jobs = list(result.scalars().all())

    next_cursor = None
    if len(jobs) > limit:
        jobs = jobs[:limit]
        next_cursor = str(jobs[-1].id)

    # Fix 17: Add total count
    count_query = select(func.count()).select_from(Job)
    if job_type is not None:
        count_query = count_query.where(Job.job_type == job_type)
    if status is not None:
        count_query = count_query.where(Job.status == status)
    total = (await db.execute(count_query)).scalar()

    return {"items": jobs, "next_cursor": next_cursor, "total": total}


@router.get("/{job_id}", response_model=JobResponse)
async def get_job(
    job_id: UUID,
    db: AsyncSession = Depends(get_db),
) -> Job:
    job = await db.get(Job, job_id)
    if job is None:
        raise HTTPException(status_code=404, detail="Job not found")
    return job


@router.post("/{job_id}/retry", response_model=JobResponse)
async def retry_job(
    job_id: UUID,
    background_tasks: BackgroundTasks,
    db: AsyncSession = Depends(get_db),
) -> Job:
    job = await db.get(Job, job_id)
    if job is None:
        raise HTTPException(status_code=404, detail="Job not found")
    if job.status != JobStatus.FAILED:
        raise HTTPException(status_code=400, detail="Only failed jobs can be retried")

    # Fix 16: Enforce retry attempt limit
    if job.attempts >= MAX_RETRIES:
        raise HTTPException(
            status_code=400,
            detail=f"Job has reached maximum retry limit ({MAX_RETRIES})",
        )

    # Bridge jobs cannot be retried — user must re-submit
    if job.job_type == JobType.RUN_BRIDGE:
        raise HTTPException(
            status_code=400,
            detail="Bridge jobs cannot be retried. Re-submit the bridge run instead.",
        )

    job.status = JobStatus.QUEUED
    job.error_message = None
    await db.flush()
    await db.refresh(job)

    # Dispatch Celery task after response (and DB commit)
    if job.job_type == JobType.PARSE_DOCUMENT:
        from src.jobs.parse_tasks import parse_document

        background_tasks.add_task(parse_document.delay, str(job.id), str(job.target_id))
    elif job.job_type == JobType.EXTRACT_DOCUMENT:
        from src.jobs.extraction_tasks import extract_document

        background_tasks.add_task(extract_document.delay, str(job.id), str(job.target_id))
    elif job.job_type == JobType.RECOMPUTE_SCORECARD:
        from src.jobs.engine_tasks import recompute_scorecard

        background_tasks.add_task(
            recompute_scorecard.delay, str(job.id), str(job.target_id)
        )
    elif job.job_type == JobType.RUN_CONTRADICTIONS:
        from src.jobs.engine_tasks import run_contradictions

        background_tasks.add_task(
            run_contradictions.delay, str(job.id), str(job.target_id)
        )

    return job
