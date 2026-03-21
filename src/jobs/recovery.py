"""Stuck job recovery via periodic Celery beat task."""

from datetime import UTC, datetime, timedelta

from sqlalchemy import select
from sqlalchemy.orm import Session

from src.database import get_sync_session
from src.jobs.celery_app import celery_app
from src.models.enums import JobStatus
from src.models.job import Job
from src.utils.logging import get_logger

logger = get_logger(__name__)


def recover_stuck_jobs(session: Session, stuck_threshold_minutes: int = 15) -> int:
    """Resets jobs stuck in RUNNING state beyond the threshold.

    Args:
        session: Sync database session.
        stuck_threshold_minutes: Minutes after which a running job is
            considered stuck.

    Returns:
        The number of jobs recovered.
    """
    cutoff = datetime.now(UTC) - timedelta(minutes=stuck_threshold_minutes)
    stuck_jobs = list(
        session.execute(
            select(Job).where(
                Job.status == JobStatus.RUNNING,
                Job.started_at.is_not(None),
                Job.started_at < cutoff,
            )
        )
        .scalars()
        .all()
    )
    for job in stuck_jobs:
        job.status = JobStatus.FAILED
        job.error_message = "Recovered: task was stuck in RUNNING state"
        logger.warning(
            "Recovered stuck job",
            job_id=str(job.id),
            job_type=job.job_type,
            started_at=str(job.started_at),
        )
    session.commit()
    return len(stuck_jobs)


@celery_app.task(name="src.jobs.recovery.recover_stuck_jobs_task")
def recover_stuck_jobs_task(stuck_threshold_minutes: int = 15) -> dict:
    """Celery beat task wrapper for stuck job recovery.

    Args:
        stuck_threshold_minutes: Minutes after which a running job is
            considered stuck.

    Returns:
        Dict with the number of recovered jobs.
    """
    with get_sync_session() as session:
        recovered = recover_stuck_jobs(
            session,
            stuck_threshold_minutes=stuck_threshold_minutes,
        )
    logger.info("Recovered stuck jobs", recovered=recovered)
    return {"recovered": recovered}
