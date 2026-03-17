from datetime import UTC, datetime, timedelta

from sqlalchemy import select
from sqlalchemy.orm import Session

from src.database import get_sync_session
from src.jobs.celery_app import celery_app
from src.models.enums import JobStatus
from src.models.job import Job
from src.utils.logging import get_logger

logger = get_logger(__name__)


def recover_stuck_jobs(session: Session, stuck_threshold_minutes: int = 30) -> int:
    """Reset jobs stuck in RUNNING state for longer than the threshold."""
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
    session.commit()
    return len(stuck_jobs)


@celery_app.task(name="src.jobs.recovery.recover_stuck_jobs_task")
def recover_stuck_jobs_task(stuck_threshold_minutes: int = 30) -> dict:
    with get_sync_session() as session:
        recovered = recover_stuck_jobs(
            session,
            stuck_threshold_minutes=stuck_threshold_minutes,
        )
    logger.info("Recovered stuck jobs", recovered=recovered)
    return {"recovered": recovered}
